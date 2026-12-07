// Assembles the Ask corpus: fact cards + method passages + policy passages -> data/processed/chat/corpus.jsonl.
// Reads only the published bundle, docs/ and data/processed/chat/policy.jsonl. No network. Also writes the checker's
// gazetteer of region and measure names (web/worker/src/gazetteer.json).
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import type { Layers, Regions, Scores } from "../../src/types";
import { buildCards } from "./cards";
import { type CorpusEntry, hashEntry } from "./entry";
import { buildGazetteer } from "./gazetteer";
import { buildMethods } from "./methods";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "..");
const DATA = join(ROOT, "web", "public", "data");
const OUT = join(ROOT, "data", "processed", "chat", "corpus.jsonl");
const POLICY = join(ROOT, "data", "processed", "chat", "policy.jsonl");
// Region and measure names for the checker (C2), generated from the same cards so the two never drift apart.
const GAZETTEER = join(ROOT, "web", "worker", "src", "gazetteer.json");
const DOCS = ["docs/STAGES.md", "docs/GRANTS.md", "docs/PRESERVATION.md"];
const MAX_WORDS = 450;

const read = <T>(n: string): T => JSON.parse(readFileSync(join(DATA, n), "utf-8")) as T;

function main(): number {
  const layers = read<Layers>("layers.json");
  const cards = buildCards({ regions: read<Regions>("regions.json"), scores: read<Scores>("scores.json"), layers });
  const methods = buildMethods({ layers, docs: DOCS.map((p) => ({ path: p, markdown: readFileSync(join(ROOT, p), "utf-8") })) });
  const policy: CorpusEntry[] = existsSync(POLICY)
    ? readFileSync(POLICY, "utf-8").split("\n").filter(Boolean).map((l) => {
        const e = JSON.parse(l) as CorpusEntry;
        const { hash: _h, ...rest } = e;
        return { ...rest, hash: hashEntry(rest) };
      })
    : [];
  const all = [...cards, ...methods, ...policy].sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
  const seen = new Set<string>();
  for (const e of all) {
    if (seen.has(e.id)) throw new Error(`duplicate corpus id ${e.id}`);
    seen.add(e.id);
    if (e.text.split(/\s+/).length > MAX_WORDS) throw new Error(`${e.id}: over ${MAX_WORDS} words`);
  }
  mkdirSync(dirname(OUT), { recursive: true });
  writeFileSync(OUT, all.map((e) => JSON.stringify(e)).join("\n") + "\n", "utf-8");
  writeFileSync(GAZETTEER, JSON.stringify(buildGazetteer(all), null, 1) + "\n", "utf-8");
  const n = (k: string) => all.filter((e) => e.kind === k).length;
  console.log(`corpus: ${all.length} entries (cards ${n("card")}, methods ${n("method")}, policy ${n("policy")})`);
  return 0;
}

process.exit(main());
