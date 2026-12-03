// Runs eval/questions.json against a local Worker started with --var EVAL:true and writes qa/ask_eval_<model>.json.
// Not run by the build or the tests. A person then reads every answer and marks any wrong figure
// (the "reader" column in qa/ask_eval_2026-12.md). See eval/README.md.
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "..");
const BASE = process.env.ASK ?? "http://127.0.0.1:8787";
const MODEL = process.argv[2] ?? "unknown-model";
type Q = { q: string; lang: "en" | "fr"; region: string | null; expect: "answer" | "sources" | "no_match" };
type Body = { mode?: string; reason?: string; text?: string; debug?: { best: number }; sources?: unknown[] };

async function main() {
  const qs = JSON.parse(readFileSync(join(ROOT, "web", "worker", "eval", "questions.json"), "utf-8")) as Q[];
  const rows = [];
  for (const q of qs) {
    const t0 = Date.now();
    const r = await fetch(`${BASE}/api/ask`, { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: q.q, lang: q.lang, region: q.region, lens: null }) });
    // A non-JSON body (an HTML error page) or a 429 is recorded, not fatal.
    let body: Body | null = null;
    try { body = (await r.json()) as Body; } catch { body = null; }
    const mode = body?.mode;
    const got = r.status === 429 || mode === undefined || (mode !== "answer" && mode !== "sources") ? `http_${r.status}`
      : mode === "answer" ? "answer" : (body?.reason ?? "unknown");
    const pass = q.expect === "sources" ? mode === "sources" : q.expect === got;
    rows.push({ ...q, got, pass, best: body?.debug?.best ?? null, text: body?.text ?? null, sources: body?.sources?.length ?? 0, ms: Date.now() - t0 });
    await new Promise((res) => setTimeout(res, 11000));   // stay under the 6-per-minute rate limit
  }
  const out = join(ROOT, "qa", `ask_eval_${MODEL.replace(/[^a-z0-9.-]+/gi, "_")}.json`);
  writeFileSync(out, JSON.stringify(rows, null, 1));
  console.log(`${rows.filter((r) => r.pass).length}/${rows.length} matched expectation -> ${out}`);
}

main().catch((e) => { console.error(String(e)); process.exit(1); });
