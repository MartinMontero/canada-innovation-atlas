// Local-only indexer, run with `wrangler dev -c worker/wrangler.indexer.jsonc` (remote bindings).
// Embeds corpus entries with bge-m3 and writes them to Vectorize and D1. Never deployed.
import { EMBED_MODEL } from "./models";

interface IEnv { AI: Ai; VEC: VectorizeIndex; DB: D1Database; }
interface In { id: string; kind: string; lang: string; title: string; text: string; url: string; vintage: string;
  region: string | null; level: string | null; measure: string | null; status: string | null; licence: string; hash: string; }

/** Vectorize ids are limited to 64 bytes, so entries are keyed by the first 40 hex characters of SHA-256(id). */
export async function vidOf(id: string): Promise<string> {
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(id));
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, "0")).join("").slice(0, 40);
}

export function isLocal(req: Request): boolean {
  const h = new URL(req.url).hostname;
  return h === "127.0.0.1" || h === "localhost" || h === "[::1]";
}

const UPSERT = `INSERT INTO entries (id, vid, kind, lang, title, text, url, vintage, region, level, measure, status, licence, hash)
VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9, ?10, ?11, ?12, ?13, ?14)
ON CONFLICT(id) DO UPDATE SET kind=excluded.kind, lang=excluded.lang, title=excluded.title, text=excluded.text,
url=excluded.url, vintage=excluded.vintage, region=excluded.region, level=excluded.level, measure=excluded.measure,
status=excluded.status, licence=excluded.licence, hash=excluded.hash`;

/** Local, not cross-site (no Origin, so no browser page sent it), and carrying the loader's custom header. A custom header
 *  forces a CORS preflight in browsers, and OPTIONS is never answered, so web pages cannot reach the write routes. */
export function allowed(req: Request): boolean {
  return isLocal(req) && req.method !== "OPTIONS" && !req.headers.has("Origin") && req.headers.get("X-Atlas-Indexer") === "1";
}

async function embed(env: IEnv, items: In[]): Promise<number[][]> {
  const out = (await env.AI.run(EMBED_MODEL, { text: items.map((e) => `${e.title}
${e.text}`) })) as { data: number[][] };
  if (!out.data || out.data.length !== items.length) throw new Error(`embedding count ${out.data?.length} for ${items.length} items`);
  return out.data;
}

export default {
  async fetch(req: Request, env: IEnv): Promise<Response> {
    if (!allowed(req)) return new Response("Not found", { status: 404 });
    try {
      return await handle(req, env);
    } catch (e) {
      return Response.json({ error: String(e) }, { status: 500 });
    }
  },
} satisfies ExportedHandler<IEnv>;

async function handle(req: Request, env: IEnv): Promise<Response> {
  {
    const path = new URL(req.url).pathname;
    if (path === "/dims") {
      const out = (await env.AI.run(EMBED_MODEL, { text: ["dimension check"] })) as { data: number[][] };
      return Response.json({ dims: out.data[0]!.length });
    }
    if (path === "/hashes") {
      const rows = (await env.DB.prepare("SELECT id, hash FROM entries").all<{ id: string; hash: string }>()).results;
      return Response.json(Object.fromEntries(rows.map((r) => [r.id, r.hash])));
    }
    if (path === "/upsert" && req.method === "POST") {
      const items = (await req.json()) as In[];
      if (items.length > 50) return new Response("max 50 per batch", { status: 400 });
      const data = await embed(env, items);
      const vids = await Promise.all(items.map((e) => vidOf(e.id)));
      await env.VEC.upsert(items.map((e, i) => ({ id: vids[i]!, values: data[i]!, metadata: { kind: e.kind, lang: e.lang } })));
      await env.DB.batch(items.map((e, i) => env.DB.prepare(UPSERT).bind(e.id, vids[i], e.kind, e.lang, e.title, e.text, e.url,
        e.vintage, e.region, e.level, e.measure, e.status, e.licence, e.hash)));
      return Response.json({ upserted: items.length });
    }
    if (path === "/delete" && req.method === "POST") {
      const { ids } = (await req.json()) as { ids: string[] };
      const vids = await Promise.all(ids.map(vidOf));
      if (vids.length) await env.VEC.deleteByIds(vids);
      await env.DB.batch(ids.map((id) => env.DB.prepare("DELETE FROM entries WHERE id = ?1").bind(id)));
      return Response.json({ deleted: ids.length });
    }
    return new Response("Not found", { status: 404 });
  }
}
