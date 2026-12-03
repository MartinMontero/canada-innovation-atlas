// The checker (spec §4). Decides whether a generated answer may be shown. Deterministic, no I/O.
import { appearsIn, EXACT, GREATER, hasOddNumeral, LESSER, matches, numberWords, RATIO, statesUnavailable,
  stripTime, SUPERLATIVE, ZERO } from "./lexicon";
import { extractNumbers, sameNumber, type Num } from "./numbers";
import { mask } from "./tokens";
import type { Entry, Lang } from "./types";

export interface Failure { rule: 1 | 2 | 3 | 4 | 5; detail: string; }

const CITES = /(?:\s*\[([^\[\]\s]+)\])+/g;
const ONE_CITE = /\[([^\[\]\s]+)\]/g;
const ABBR = /(?:^|\s)(?:St|Ste|Mt|Dr|No|Inc|Ltd|Co|Mme|e\.g|i\.e|p\.ex)\.$/;
const FRAMING_MAX_WORDS = 12;   // first segment only
const OTHER_MAX_WORDS = 3;      // any other uncited text: 4+ words fails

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
const isEstimate = (e: Entry) => e.status === "estimated" || e.text.includes("≈");
const isNa = (e: Entry) => e.status === "na" || e.status === "blocked";

/** Rules 3-5 and number words on one sentence, against the entries it is held to. Returns the rules hit. */
function lexical(sentence: string, lang: Lang, entries: Entry[], f: Failure[]): number {
  const s = stripTime(sentence);
  const texts = entries.map((e) => e.text);
  const before = f.length;
  if (entries.some(isEstimate) && EXACT.test(s)) f.push({ rule: 3, detail: "estimate called measured or exact" });
  const nm = entries.filter(isNa);
  if (nm.length && ZERO.test(s) && !statesUnavailable(s) && !nm.some((e) => statesUnavailable(e.text) && false))
    f.push({ rule: 4, detail: "N/A value stated as zero or none" });
  for (const h of matches(SUPERLATIVE, s))
    if (!appearsIn(h, texts)) f.push({ rule: 5, detail: `rank or superlative not stated by the cards: ${h}` });
  const blanked = (() => { let t = s; for (const n of extractNumbers(s, lang, { answer: true })) t = t.slice(0, n.index) + " ".repeat(n.end - n.index) + t.slice(n.end); return t; })();
  for (const w of numberWords(blanked, lang))
    if (!appearsIn(w, texts)) f.push({ rule: 2, detail: `number word "${w}" not in cited entries` });
  if (hasOddNumeral(s)) f.push({ rule: 2, detail: "non-ASCII digit or Roman numeral" });
  return f.length - before;
}

/** Comparatives (I2): exactly two numbers from two different cited entries, direction agreeing with the words. */
function comparison(claim: string, lang: Lang, entries: Entry[], pool: { n: Num; entry: Entry }[], f: Failure[]) {
  const s = stripTime(claim);
  const texts = entries.map((e) => e.text);
  const g = matches(GREATER, s).filter((h) => !appearsIn(h, texts));
  const l = matches(LESSER, s).filter((h) => !appearsIn(h, texts));
  const r = matches(RATIO, s).filter((h) => !appearsIn(h, texts));
  if (!g.length && !l.length && !r.length) return;
  const fail = (why: string) => f.push({ rule: 5, detail: `comparison not stated by the cards: ${why}` });
  if (r.length) return fail(`ratio or share word "${r[0]}"`);
  if (g.length && l.length) return fail("mixed directions");
  const nums = extractNumbers(s, lang, { answer: true });
  if (nums.length !== 2) return fail("needs exactly two cited values");
  const src = (n: Num) => new Set(pool.filter((p) => sameNumber(n, p.n, p.entry.text)).map((p) => p.entry.id));
  const [a, b] = [src(nums[0]!), src(nums[1]!)];
  if (![...a].some((x) => [...b].some((y) => x !== y))) return fail("the two values must come from two different entries");
  const ok = g.length ? nums[0]!.value > nums[1]!.value : nums[0]!.value < nums[1]!.value;
  if (!ok) fail("direction contradicts the values");
}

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

  // Uncited text (C6): framing is allowed only before the first citation (no digit, <= 12 words); anywhere else it
  // must be a tiny connective. Rules 2-5 run on it too, against every cited entry.
  const uncited = (s: string, first: boolean) => {
    const hits = lexical(s, lang, all, f);
    if (/\d/.test(s) || hits || words(s) > (first ? FRAMING_MAX_WORDS : OTHER_MAX_WORDS))
      f.push({ rule: 1, detail: `uncited text: ${s.slice(0, 60)}` });
  };
  if (trailing) uncited(trailing, false);

  segments.forEach(({ body, ids }, i) => {
    const sents = sentences(body);
    for (const s of sents.slice(0, -1)) uncited(s, i === 0);
    const cited = ids.map((id) => given.get(id));
    if (cited.some((e) => !e)) { f.push({ rule: 1, detail: `unknown id in ${ids.join(",")}` }); return; }
    const entries = cited as Entry[];
    const claim = sents[sents.length - 1] ?? body;
    // Numbers resolve only to entries that hold a value (C5); literal tokens (C1) may come from any cited entry.
    const pool = entries.filter((e) => !isNa(e)).flatMap((e) => extractNumbers(e.text, e.lang).map((n) => ({ n, entry: e })));
    const have = new Set(entries.flatMap((e) => [...mask(e.text).literals]));
    for (const lit of mask(claim).literals) if (!have.has(lit)) f.push({ rule: 2, detail: `${lit} not in cited entries` });
    for (const n of extractNumbers(claim, lang, { answer: true })) {
      const hits = pool.filter((p) => sameNumber(n, p.n, p.entry.text));
      // Prefer the hit whose ≈ matches the answer's, so identical digits with and without ≈ resolve fairly.
      const hit = hits.find((p) => p.n.approx === n.approx) ?? hits[0];
      if (!hit) { f.push({ rule: 2, detail: `number ${n.raw} not in cited entries` }); continue; }
      // ≈ is judged per number from the entry text (formatMetric puts it on the estimated value only).
      if (hit.n.approx && !n.approx) f.push({ rule: 3, detail: `≈ dropped on ${n.raw}` });
    }
    lexical(claim, lang, entries, f);
    comparison(claim, lang, entries, pool, f);
  });
  return f;
}
