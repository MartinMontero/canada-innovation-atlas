// The checker (spec §4). Decides whether a generated answer may be shown. Deterministic, no I/O.
//
// Accepted limitations (documented, not fixed):
//  - a non-chain N/A card co-cited with a valued card: a value resolves to the valued card;
//  - "last/past 12 months" fails rule 2 unless 12 appears in a cited entry (safe false fail);
//  - accounting-parenthesis negatives "($21 million)" are not read as negatives;
//  - a number may come from a different field of the same cited entry.
import { appearsIn, EXACT, GREATER, hasOddNumeral, LESSER, numberWords, phrases, RATIO, RATIO_VERB, statesUnavailable,
  stated, stripPlaces, stripTime, SUPERLATIVE, ZERO } from "./lexicon";
import { extractNumbers, isYear, sameNumber, type Num } from "./numbers";
import { mask } from "./tokens";
import type { Entry, Lang } from "./types";

export interface Failure { rule: 1 | 2 | 3 | 4 | 5; detail: string; }

const CITES = /(?:\s*\[([^\[\]\s]+)\])+/g;
const ONE_CITE = /\[([^\[\]\s]+)\]/g;
const ABBR = /(?:^|[\s-])(?:St|Ste|Mt|Dr|No|Inc|Ltd|Co|Mme|e\.g|i\.e|p\.ex)\.$/;
const FRAMING_MAX_WORDS = 12;   // the answer's first sentence only
const LETTERS = /[\p{L}\p{N}]/u;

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
  return out.filter((x) => LETTERS.test(x));   // bare punctuation left between citations is not a sentence
}

const words = (s: string) => (s.trim() ? s.trim().split(/\s+/).length : 0);
const isEstimate = (e: Entry) => e.status === "estimated" || e.text.includes("≈");
const isNa = (e: Entry) => e.status === "na" || e.status === "blocked";

/** Vocabulary rules on one sentence, against the entries it is held to. `claim` sentences get their comparatives judged
 *  by comparison(); uncited sentences fail on any comparative hit. Returns how many failures it added. */
function lexical(sentence: string, lang: Lang, entries: Entry[], f: Failure[], claim: boolean): number {
  const s0 = stripTime(sentence);
  const s = stripPlaces(s0, entries);   // place names are not claims (R3-S3); same length, so indexes line up
  const before = f.length;
  if (entries.some(isEstimate) && EXACT.test(s)) f.push({ rule: 3, detail: "estimate called measured or exact" });
  if (entries.some(isNa) && ZERO.test(s) && !statesUnavailable(s)) f.push({ rule: 4, detail: "N/A value stated as zero or none" });
  for (const h of phrases(SUPERLATIVE, s))
    if (!stated(h, entries, s)) f.push({ rule: 5, detail: `rank or superlative not stated by the cards: ${h.phrase}` });
  if (!claim)
    for (const h of [...phrases(GREATER, s), ...phrases(LESSER, s), ...phrases(RATIO, s)])
      if (!stated(h, entries, s)) f.push({ rule: 5, detail: `comparison not stated by the cards: ${h.phrase}` });
  for (const h of phrases(RATIO_VERB, s))
    if (!appearsIn(h.phrase.split(/[\s-]/)[0]!, entries.map((e) => e.text))) f.push({ rule: 2, detail: `computed claim: ${h.phrase}` });
  let blanked = s;
  for (const n of extractNumbers(s, lang, { answer: true })) blanked = blanked.slice(0, n.index) + " ".repeat(n.end - n.index) + blanked.slice(n.end);
  blanked = blanked.replace(/(?:pour|per) cent/giu, (m) => " ".repeat(m.length));   // a percent sign, not "cent" (R2-M2)
  for (const w of numberWords(blanked, lang))
    if (!appearsIn(w, entries.map((e) => e.text))) f.push({ rule: 2, detail: `number word "${w}" not in cited entries` });
  if (hasOddNumeral(s)) f.push({ rule: 2, detail: "non-ASCII digit, fraction or Roman numeral" });
  return f.length - before;
}

/** Comparatives (I2): exactly two values (plain years do not count and cannot be compared) from two different cited
 *  entries, in the direction the words say. */
function comparison(claim: string, lang: Lang, entries: Entry[], pool: { n: Num; entry: Entry }[], f: Failure[]) {
  const s = stripPlaces(stripTime(claim), entries);
  const g = phrases(GREATER, s).filter((h) => !stated(h, entries, s));
  const l = phrases(LESSER, s).filter((h) => !stated(h, entries, s));
  const r = phrases(RATIO, s).filter((h) => !stated(h, entries, s));
  if (!g.length && !l.length && !r.length) return;
  const fail = (why: string) => f.push({ rule: 5, detail: `comparison not stated by the cards: ${why}` });
  if (r.length) return fail(`ratio or share word "${r[0]!.phrase}"`);
  if (g.length && l.length) return fail("mixed directions");
  const nums = extractNumbers(claim, lang, { answer: true }).filter((n) => !isYear(n));
  if (nums.length !== 2) return fail("needs exactly two cited values");
  const src = (n: Num) => new Set(pool.filter((p) => sameNumber(n, p.n, p.entry.kind === "card" ? p.entry.text : undefined)).map((p) => p.entry.id));
  const [a, b] = [src(nums[0]!), src(nums[1]!)];
  if (![...a].some((x) => [...b].some((y) => x !== y))) return fail("the two values must come from two different entries");
  const ok = g.length ? nums[0]!.value > nums[1]!.value : nums[0]!.value < nums[1]!.value;
  if (!ok) fail("direction contradicts the values");
}

/** A literal token (table id, period, quarter, denominator ...) must appear in a cited entry. A key ending in ":" (no
 *  unit class, no year) matches any entry key with that prefix (R3-U2, R3-U3). */
const literalOk = (lit: string, have: Set<string>) => (lit.endsWith(":") ? [...have].some((k) => k.startsWith(lit)) : have.has(lit));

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
  if (!segments.length) return [{ rule: 1, detail: "no citations" }];
  const trailing = text.slice(last).replace(/^[\s.,;:!?]+/, "");
  const all = [...new Set(segments.flatMap((s) => s.ids))].map((id) => given.get(id)).filter((e): e is Entry => !!e);

  // Uncited text (C6, R2-I3, R3-S1): exactly one framing sentence is allowed, the answer's first (no digit, <= 12 words,
  // no vocabulary hit). Every other sentence must carry a citation. Rules 2-5 run on it all, against every cited entry.
  const uncited = (s: string, first: boolean) => {
    const hits = lexical(s, lang, all, f, false);
    if (!first || /\d/.test(s) || hits || words(s) > FRAMING_MAX_WORDS) f.push({ rule: 1, detail: `uncited text: ${s.slice(0, 60)}` });
  };
  if (LETTERS.test(trailing)) uncited(trailing, false);

  segments.forEach(({ body, ids }, i) => {
    const sents = sentences(body);
    sents.slice(0, -1).forEach((s, j) => uncited(s, i === 0 && j === 0));
    const cited = ids.map((id) => given.get(id));
    if (cited.some((e) => !e)) { f.push({ rule: 1, detail: `unknown id in ${ids.join(",")}` }); return; }
    const entries = cited as Entry[];
    const claim = sents[sents.length - 1] ?? body;
    // Numbers resolve to entries that hold a value (C5); chain cards always give their stage values (R2-I2: a stage
    // slot that says Not available has no number). Literal tokens (C1) may come from any cited entry.
    const pool = entries.filter((e) => !isNa(e) || e.measure === "chain")
      .flatMap((e) => extractNumbers(e.text, e.lang).map((n) => ({ n, entry: e })));
    const have = new Set(entries.flatMap((e) => [...mask(e.text).literals]));
    for (const lit of mask(claim).literals) if (!literalOk(lit, have)) f.push({ rule: 2, detail: `${lit} not in cited entries` });
    for (const n of extractNumbers(claim, lang, { answer: true })) {
      if (n.glued) { f.push({ rule: 2, detail: `unknown unit glued to ${n.raw}` }); continue; }
      if (n.unit && !entries.some((e) => appearsIn(n.unit!, [e.text]))) { f.push({ rule: 2, detail: `unknown unit "${n.unit}" after ${n.raw}` }); continue; }
      // The label-scale and percent-label allowances are for cards only; a policy number must carry its own (R2-M4).
      const hits = pool.filter((p) => sameNumber(n, p.n, p.entry.kind === "card" ? p.entry.text : undefined));
      // Prefer the hit whose ≈ matches the answer's, so identical digits with and without ≈ resolve fairly.
      const hit = hits.find((p) => p.n.approx === n.approx) ?? hits[0];
      if (!hit) { f.push({ rule: 2, detail: `number ${n.raw} not in cited entries` }); continue; }
      // ≈ is judged per number from the entry text (formatMetric puts it on the estimated value only).
      if (hit.n.approx && !n.approx) f.push({ rule: 3, detail: `≈ dropped on ${n.raw}` });
    }
    lexical(claim, lang, entries, f, true);
    comparison(claim, lang, entries, pool, f);
  });
  return f;
}
