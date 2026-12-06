// Diffs data/processed/chat/corpus.jsonl against D1 and drives the local indexer.
// Start the indexer first:  cd web; npx wrangler dev -c worker/wrangler.indexer.jsonc --port 8788 --ip 127.0.0.1
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { batches } from "./batches";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "..");
const BASE = process.env.INDEXER ?? "http://127.0.0.1:8788";
const BATCH = 50;
const HEADERS = { "X-Atlas-Indexer": "1" };
type E = { id: string; hash: string; title: string; text: string };

async function main() {
  const corpus = readFileSync(join(ROOT, "data", "processed", "chat", "corpus.jsonl"), "utf-8")
    .split("\n").filter(Boolean).map((l) => JSON.parse(l) as E);
  const hr = await fetch(`${BASE}/hashes`, { headers: HEADERS });
  if (!hr.ok) throw new Error(`hashes: HTTP ${hr.status} ${await hr.text()}`);
  const have = (await hr.json()) as Record<string, string>;
  const changed = corpus.filter((e) => have[e.id] !== e.hash);
  const ids = new Set(corpus.map((e) => e.id));
  const removed = Object.keys(have).filter((id) => !ids.has(id));
  const tokens = changed.reduce((n, e) => n + Math.ceil((e.title.length + e.text.length) / 4), 0);
  console.log(`corpus ${corpus.length}, changed ${changed.length}, removed ${removed.length}, ≈${Math.ceil(tokens * 1075 / 1e6)} Neurons to embed`);
  const groups = batches(changed);
  for (const [i, group] of groups.entries()) {
    const r = await fetch(`${BASE}/upsert`, { method: "POST", headers: { ...HEADERS, "Content-Type": "application/json" },
      body: JSON.stringify(group) });
    if (!r.ok) throw new Error(`upsert batch ${i} of ${groups.length}: HTTP ${r.status} ${await r.text()}`);
  }
  for (let i = 0; i < removed.length; i += BATCH) {
    const r = await fetch(`${BASE}/delete`, { method: "POST", headers: { ...HEADERS, "Content-Type": "application/json" },
      body: JSON.stringify({ ids: removed.slice(i, i + BATCH) }) });
    if (!r.ok) throw new Error(`delete batch ${i / BATCH}: HTTP ${r.status} ${await r.text()}`);
  }
  console.log("index up to date");
}

main().catch((e) => { console.error(String(e)); process.exit(1); });
