// Ask the atlas Worker: POST /api/ask; everything else is the static site (assets). No logging of
// questions, answers or IPs (observability is off in wrangler.jsonc; nothing here calls console).
import { addSpend, spent } from "./budget";
import { handleAsk, type Deps } from "./ask";
import { extractText } from "./generate";
import { EMBED_MODEL, MAX_OUTPUT_TOKENS, MODELS } from "./models";
import type { Entry, Env, Lang } from "./types";

const MAX_BODY = 4096;
const COLS = "id, vid, kind, lang, title, text, url, vintage, region, level, measure, status";

/** The IP is only ever used as this one-way hash, as the rate-limit key; it is not stored. */
async function clientKey(req: Request): Promise<string> {
  const ip = req.headers.get("CF-Connecting-IP") ?? "unknown";
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(`ask:${ip}`));
  return [...new Uint8Array(d)].slice(0, 12).map((b) => b.toString(16).padStart(2, "0")).join("");
}

function deps(env: Env): Deps {
  const model = MODELS[env.GEN_MODEL];
  if (!model) throw new Error(`unknown GEN_MODEL ${env.GEN_MODEL}`);
  const now = () => new Date();
  return {
    model, minScore: Number(env.MIN_SCORE),
    limit: async (key) => (await env.ASK_LIMITER.limit({ key })).success,
    regionExists: async (id) => !!(await env.DB.prepare("SELECT 1 FROM entries WHERE region = ?1 LIMIT 1").bind(id).first()),
    embed: async (text) => ((await env.AI.run(EMBED_MODEL, { text: [text] })) as { data: number[][] }).data[0]!,
    vectorSearch: async (v, topK) => (await env.VEC.query(v, { topK })).matches.map((m) => ({ vid: m.id, score: m.score })),
    textSearch: async (q, topK) => (await env.DB.prepare(
      "SELECT e.vid AS vid FROM entries_fts JOIN entries e ON e.rowid = entries_fts.rowid WHERE entries_fts MATCH ?1 ORDER BY bm25(entries_fts) LIMIT ?2")
      .bind(q, topK).all<{ vid: string }>()).results.map((r) => r.vid),
    entriesByVid: async (vids) => vids.length ? (await env.DB.prepare(
      `SELECT ${COLS} FROM entries WHERE vid IN (${vids.map((_, i) => `?${i + 1}`).join(",")})`).bind(...vids).all<Entry>()).results : [],
    regionCards: async (region, lang: Lang, measures) => {
      const ms = measures ?? [];
      const filter = ms.length ? ` AND measure IN (${ms.map((_, i) => `?${i + 3}`).join(",")})` : "";
      return (await env.DB.prepare(`SELECT ${COLS} FROM entries WHERE kind = 'card' AND region = ?1 AND lang = ?2${filter} ORDER BY id`)
        .bind(region, lang, ...ms).all<Entry>()).results;
    },
    generate: async (messages) => extractText(await env.AI.run(model.id as Parameters<Ai["run"]>[0],
      { messages, max_tokens: MAX_OUTPUT_TOKENS, temperature: 0, ...model.extra } as never)),
    spent: () => spent(env.KV, now()), addSpend: (n) => addSpend(env.KV, n, now()),
  };
}

export default {
  async fetch(req: Request, env: Env): Promise<Response> {
    const url = new URL(req.url);
    if (url.pathname !== "/api/ask") return env.ASSETS.fetch(req);
    if (env.ASK_ENABLED !== "true") return new Response("Not found", { status: 404 });
    if (req.method !== "POST") return new Response("Method not allowed", { status: 405, headers: { Allow: "POST" } });
    const fail = (status: number) => Response.json({ mode: "sources", reason: "error", sources: [] }, { status, headers: { "Cache-Control": "no-store" } });
    if (Number(req.headers.get("Content-Length") ?? 0) > MAX_BODY) return fail(400);
    const text = await req.text().catch(() => "");
    if (text.length > MAX_BODY) return fail(400);
    let body: unknown = null;
    try { body = JSON.parse(text); } catch { /* validate rejects null */ }
    let r: Awaited<ReturnType<typeof handleAsk>>;
    try { r = await handleAsk(body, await clientKey(req), deps(env), env.EVAL === "true"); } catch { return fail(500); }
    return Response.json(r.body, { status: r.status, headers: { "Cache-Control": "no-store" } });
  },
} satisfies ExportedHandler<Env>;
