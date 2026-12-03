// The checker (spec §4). Decides whether a generated answer may be shown. Deterministic, no I/O.
import { extractNumbers, sameNumber, TABLE_ID, type Num } from "./numbers";
import type { Entry, Lang } from "./types";

export interface Failure { rule: 1 | 2 | 3 | 4 | 5; detail: string; }

const CITES = /(?:\s*\[([^\[\]\s]+)\])+/g;
const ONE_CITE = /\[([^\[\]\s]+)\]/g;
const ABBR = /(?:^|\s)(?:St|Ste|Mt|Dr|No|Inc|Ltd|Co|Mme|e\.g|i\.e|p\.ex)\.$/;
const FRAMING_MAX_WORDS = 12;
// JavaScript's \b is ASCII-only even with the u flag ("élevé," has no \b after é), so word edges use
// Unicode lookarounds.
const words_ = (alt: string) => new RegExp(`(?<![\\p{L}\\p{N}])(?:${alt})(?![\\p{L}\\p{N}])`, "iu");
const EXACT = words_("measured|exact(?:ly)?|precise(?:ly)?|mesur[ée]e?s?|exacte?s?|exactement|précisément");
const ZERO = words_("zero|none|nil|z[ée]ro|aucune?|nulle?");
const SUPERLATIVE = words_("highest|lowest|most|least|first|last|top|leading|largest|smallest|best|worst|ranks?|ranked|" +
  "plus élevée?s?|plus faibles?|plus bas(?:se)?s?|premi(?:er|ère)s?|derni(?:er|ère)s?|meilleure?s?|pire|classée?s?|rang");
const COMPARATIVE = words_("(?:more|less|fewer)[^.]{0,40}?than|higher|lower|greater|smaller|ahead of|behind|" +
  "(?:plus|moins)[^.]{0,40}?que|supérieure?s?|inférieure?s?|devance|dépasse");

function sentences(s: string): string[] {
  const out: string[] = [];
  let start = 0;
  const re = /[.!?]\s+(?=[\p{Lu}«"])/gu;
  for (let m = re.exec(s); m; m = re.exec(s)) {
    const piece = s.slice(start, m.index + 1);
    if (ABBR.test(piece.trimEnd())) continue;
    out.push(piece.trim());
    start = m.index + m[0].length;
  }
  const rest = s.slice(start).trim();
  if (rest) out.push(rest);
  return out;
}

const words = (s: string) => (s.trim() ? s.trim().split(/\s+/).length : 0);
const isFraming = (s: string) => !/\d/.test(s) && words(s) <= FRAMING_MAX_WORDS;

export function check(answer: string, lang: Lang, given: Map<string, Entry>): Failure[] {
  const f: Failure[] = [];
  const text = answer.trim();
  if (!text || text === "NO_ANSWER") return [{ rule: 1, detail: "no answer text" }];
  const segments: { body: string; ids: string[] }[] = [];
  let last = 0;
  for (let m = CITES.exec(text); m; m = CITES.exec(text)) {
    segments.push({ body: text.slice(last, m.index), ids: [...m[0].matchAll(ONE_CITE)].map((x) => x[1]!) });
    last = m.index + m[0].length;
  }
  CITES.lastIndex = 0;
  const trailing = text.slice(last).replace(/^[\s.,;:!?]+/, "");
  if (!segments.length) return [{ rule: 1, detail: "no citations" }];
  if (trailing && !isFraming(trailing)) f.push({ rule: 1, detail: `uncited text: ${trailing.slice(0, 60)}` });

  for (const { body, ids } of segments) {
    const sents = sentences(body);
    for (const s of sents.slice(0, -1)) if (!isFraming(s)) f.push({ rule: 1, detail: `uncited sentence: ${s.slice(0, 60)}` });
    const cited = ids.map((id) => given.get(id));
    if (cited.some((e) => !e)) { f.push({ rule: 1, detail: `unknown id in ${ids.join(",")}` }); continue; }
    const entries = cited as Entry[];
    const claim = sents[sents.length - 1] ?? body;
    const pool: { n: Num; entry: Entry }[] = entries.flatMap((e) => extractNumbers(e.text, e.lang).map((n) => ({ n, entry: e })));
    for (const id of claim.match(TABLE_ID) ?? [])
      if (!entries.some((e) => e.text.includes(id))) f.push({ rule: 2, detail: `table id ${id} not in cited entries` });
    for (const n of extractNumbers(claim, lang)) {
      const hits = pool.filter((p) => sameNumber(n, p.n));
      // Prefer the hit whose ≈ matches the answer's, so identical digits once with and once without ≈ resolve fairly.
      const hit = hits.find((p) => p.n.approx === n.approx) ?? hits[0];
      if (!hit) { f.push({ rule: 2, detail: `number ${n.raw} not in cited entries` }); continue; }
      // ≈ is judged per number from the entry text (formatMetric puts it on the estimated value only), so the
      // year in "≈ 51,200 (2022)" does not need one.
      if (hit.n.approx && !n.approx) f.push({ rule: 3, detail: `≈ dropped on ${n.raw}` });
    }
    const citesEstimate = entries.some((e) => e.status === "estimated" || e.text.includes("≈"));
    if (citesEstimate && EXACT.test(claim)) f.push({ rule: 3, detail: "estimate called measured or exact" });
    if (entries.some((e) => e.status === "na" || e.status === "blocked") && ZERO.test(claim))
      f.push({ rule: 4, detail: "N/A value stated as zero or none" });
    if (SUPERLATIVE.test(claim)) f.push({ rule: 5, detail: "rank or superlative not stated by the cards" });
    else if (COMPARATIVE.test(claim)) {
      const valued = entries.filter((e) => e.kind === "card" && (e.status === "ok" || e.status === "estimated"));
      const nums = extractNumbers(claim, lang).length;
      if (valued.length < 2 || nums < 2) f.push({ rule: 5, detail: "comparison without both cited values" });
    }
  }
  return f;
}
