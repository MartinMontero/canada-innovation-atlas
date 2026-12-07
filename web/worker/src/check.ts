// The checker (spec §4). Decides whether a generated answer may be shown. Deterministic, no I/O.
//
// Accepted limitations (documented, not fixed):
//  - a non-chain N/A card co-cited with a valued card: a value resolves to the valued card;
//  - "last/past 12 months" fails rule 2 unless 12 appears in a cited entry (safe false fail);
//  - accounting-parenthesis negatives "($21 million)" are not read as negatives;
//  - a number may come from a different field of the same cited entry;
//  - (fix4/fix5, safe false fails) a card's note/source numbers are not quotable, except plain years (R5-6); a value
//    placed between a card's subject and its phrase ("science (75) is ahead of startups") breaks the positional
//    exemption; correct passive, fronted, equal or "-er" comparisons without "than" ("A was outpaced by B", "Compared
//    with A, B ...", "the wealthier city") fail; "latest" outside "latest available" is a superlative (R5-1);
//  - the first sentence may still be uncited framing (<= 12 words, no digit, no vocabulary hit), unless it is a list item;
//  - (final review, safe false fails) a card figure must carry its denominator in its own sentence, so "Montréal's was
//    $63,925" after a sentence that gave "GDP per person" fails (A2); a note-only year beside a value fails (A3); a
//    place named after its figure is read against the place before it (C2, see places.ts for what C2 does not cover).
import { B0, B1, BARE_LEAD, COMPARE_FRAME, EQUAL, ER_WORD, GREATER, LESSER, MORE_WORD, NEGATION, PERCENTILE_ORDINAL, RATIO, RATIO_VERB,
  SUPERLATIVE, THAN_AFTER, TREND, UNKNOWN_CMP } from "./claims";
import { esc, stripPlaces, valueSegment } from "./entry";
import { appearsIn, EXACT, hasOddNumeral, numberWords, phrases, statesUnavailable, stated, statedPhrase, stripTime,
  ZERO } from "./lexicon";
import { extractNumbers, isYear, sameNumber, type Num } from "./numbers";
import { misattributed } from "./places";
import { mask, norm } from "./tokens";
import type { Entry, Lang } from "./types";

export interface Failure { rule: 1 | 2 | 3 | 4 | 5; detail: string; }
/** A quotable entry number; `label` is the card value segment (scale and percent labels), undefined for other entries. */
interface Pooled { n: Num; entry: Entry; label: string | undefined; }

const CITES = /(?:\s*\[([^\[\]\s]+)\])+/g;
const ONE_CITE = /\[([^\[\]\s]+)\]/g;
const ABBR = /(?:^|[\s(/-])(?:St|Ste|Mt|Dr|No|Inc|Ltd|Co|Mme|e\.g|i\.e|p\.ex|pop|hab|km|p|vs|approx|env)\.$/i;
const FRAMING_MAX_WORDS = 12;   // the answer's first sentence only
const LETTERS = /[\p{L}\p{N}]/u;
// List items ("- ", "* ", "• ", "1. ", "1) " at a line start) are their own sentences; the marker is blanked (same
// length) before anything else, so "1." is never read as a figure (R4-4).
const LIST_MARKER = /^[^\S\n]*(?:[-*•]|\d{1,2}[.)])[^\S\n]+/gmu;

/** Sentence boundaries (R4-4): [.!?…] then whitespace then anything but a lower-case letter (a capital, digit, "$", "≈",
 *  quote, "(", "-" ...), unless the text before is an abbreviation; and every line break. */
function sentences(s: string): string[] {
  const out: string[] = [];
  let start = 0;
  const re = /([.!?…]+)[^\S\n]+(?![\p{Ll}\s])|[^\S\n]*\n\s*/gu;
  for (let m = re.exec(s); m; m = re.exec(s)) {
    const piece = s.slice(start, m.index + (m[1]?.length ?? 0));
    if (m[1] && ABBR.test(piece.trimEnd())) continue;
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

/** The sentence as the vocabulary tests read it: literal tokens (quarters in words, legends, ids, denominators), time
 *  phrases and cited place names (R3-S3) blanked. Every step keeps the length, so hit indexes refer to the raw sentence. */
const forWords = (sentence: string, entries: Entry[]) => stripPlaces(stripTime(mask(sentence).text), entries);

/** Vocabulary rules on one sentence, against the entries it is held to. `claim` sentences get their comparatives judged
 *  by comparison(); uncited sentences fail on any comparative hit. Returns how many failures it added. */
function lexical(sentence: string, lang: Lang, entries: Entry[], f: Failure[], claim: boolean): number {
  const s = forWords(sentence, entries);
  const before = f.length;
  if (entries.some(isEstimate) && EXACT.test(s)) f.push({ rule: 3, detail: "estimate called measured or exact" });
  if (entries.some(isNa) && ZERO.test(s) && !statesUnavailable(s)) f.push({ rule: 4, detail: "N/A value stated as zero or none" });
  for (const h of phrases(SUPERLATIVE, s))
    if (!stated(h, entries, sentence) && !percentile(h.index, s, entries) && !titleWord(h.phrase, entries)) f.push({ rule: 5, detail: `rank or superlative not stated by the cards: ${h.phrase}` });
  if (!claim) {
    for (const h of [GREATER, LESSER, UNKNOWN_CMP, RATIO].flatMap((re) => phrases(re, s)))
      if (!stated(h, entries, sentence)) f.push({ rule: 5, detail: `comparison not stated by the cards: ${h.phrase}` });
    for (const w of shapes(s, lang, entries)) f.push({ rule: 5, detail: `comparative without two cited values: ${w}` });
  }
  // Ratio verbs are computed values (rule 2); trend verbs claim a change no card shows (rule 5). Exempt only when the
  // exact phrase (hit + next word) is in a cited entry (R4-2).
  for (const h of phrases(RATIO_VERB, s))
    if (!statedPhrase(h, entries)) f.push({ rule: 2, detail: `computed claim: ${h.phrase}` });
  for (const h of phrases(TREND, s))
    if (!statedPhrase(h, entries)) f.push({ rule: 5, detail: `change over time not stated by the cards: ${h.phrase}` });
  let blanked = s;
  for (const n of extractNumbers(s, lang, { answer: true })) blanked = blanked.slice(0, n.index) + " ".repeat(n.end - n.index) + blanked.slice(n.end);
  blanked = blanked.replace(/(?:pour|per) cent/giu, (m) => " ".repeat(m.length));   // a percent sign, not "cent" (R2-M2)
  for (const w of numberWords(blanked, lang))
    if (!appearsIn(w, entries.map((e) => e.text))) f.push({ rule: 2, detail: `number word "${w}" not in cited entries` });
  if (hasOddNumeral(s)) f.push({ rule: 2, detail: "non-ASCII digit, fraction or Roman numeral" });
  return f.length - before;
}

/** "79th percentile" names a value, not a rank, when a cited entry is about percentiles and holds that value (R5-6). */
function percentile(index: number, s: string, entries: Entry[]): boolean {
  const m = PERCENTILE_ORDINAL.exec(s.slice(index));
  return !!m && entries.some((e) => /percentile|centile|median|médiane/iu.test(e.text) &&
    extractNumbers(valueSegment(e), e.lang).some((n) => n.base === Number(m[1])));
}
/** An "-est" hit that is a word of a cited entry's title (a place or measure name) is not a superlative (R5-1). */
const titleWord = (phrase: string, entries: Entry[]) => {
  const w = phrase.split(/\s/)[0]!;
  return /est$/iu.test(w) && entries.some((e) => new RegExp(`${B0}${esc(w)}${B1}`, "iu").test(e.title));
};
/** Shape-level comparatives (R5-2): "-er" words (EN) and "more/less/plus/moins <word>" without a following than/que,
 *  skipping words a cited entry itself uses. Judged only when two cited entries supply values. */
function shapes(s: string, lang: Lang, entries: Entry[]): string[] {
  // When a card is cited, only card text exempts a word: method and policy prose never vouches for a place (R5-4).
  const own = entries.some((e) => e.kind === "card") ? entries.filter((e) => e.kind === "card") : entries;
  const texts = own.map((e) => norm(e.text));
  const used = (w: string) => texts.some((t) => new RegExp(`${B0}${esc(w.toLowerCase())}${B1}`, "u").test(t));
  const out: string[] = [];
  if (lang === "en")
    for (const m of s.matchAll(new RegExp(ER_WORD.source, "giu")))
      if (!used(m[0]) && !THAN_AFTER.test(s.slice(m.index + m[0].length))) out.push(m[0]);
  for (const m of s.matchAll(new RegExp(MORE_WORD.source, "giu")))
    if (!THAN_AFTER.test(s.slice(m.index)) && !used(m[0])) out.push(m[0]);
  for (const m of s.matchAll(new RegExp(BARE_LEAD.source, "giu"))) out.push(m[0]);
  return out;
}

/** Comparatives (I2): exactly two values (plain years do not count and cannot be compared) from two different cited
 *  entries, in the direction the words say. */
function comparison(claim: string, lang: Lang, entries: Entry[], pool: Pooled[], f: Failure[]) {
  const s = forWords(claim, entries);
  const open = (re: RegExp) => phrases(re, s).filter((h) => !stated(h, entries, claim));
  const [g, l, u, r] = [open(GREATER), open(LESSER), open(UNKNOWN_CMP), open(RATIO)];
  const nums = extractNumbers(claim, lang, { answer: true }).filter((n) => !isYear(n));
  const src = (n: Num) => new Set(pool.filter((p) => sameNumber(n, p.n, p.label)).map((p) => p.entry.id));
  const sources = nums.map(src);
  // Values from two different cited entries in one sentence: any comparative shape or equality is a comparison (R5-2).
  const multi = sources.some((a, i) => sources.slice(i + 1).some((b) => [...a].some((x) => [...b].some((y) => x !== y))));
  // Shapes are judged in every claim sentence (final review A1): with fewer than two cited values there is nothing the
  // comparison could be checked against.
  const sh = shapes(s, lang, entries);
  const valued = sources.filter((x) => x.size).length;
  const eq = multi && EQUAL.test(s);
  if (!g.length && !l.length && !u.length && !r.length && !sh.length && !eq) return;
  const fail = (why: string) => f.push({ rule: 5, detail: `comparison not stated by the cards: ${why}` });
  if (r.length) return fail(`ratio or share word "${r[0]!.phrase}"`);
  if (u.length) return fail(`comparison of unknown direction "${u[0]!.phrase}"`);
  if (eq) return fail("equality between two cited values");
  if (sh.length) return valued < 2 ? fail(`comparative without two cited values "${sh[0]}"`)
    : fail(`comparison of unknown direction "${sh[0]}"`);
  if (NEGATION.test(s)) return fail("negated comparison");
  if (g.length && l.length) return fail("mixed directions");
  // Direction is read as "first value <word> second value". A hit followed by "by"/"par" is a passive or a margin, a
  // framing word ("compared with", "unlike", "par rapport à") fronts the other item, and a hit outside the two values
  // ("Higher than A is B") breaks the order: none of these can be checked, so they fail.
  const hits = [...g, ...l];
  if (hits.some((h) => /\s(?:by|par)$/iu.test(h.phrase))) return fail("passive or margin (by/par)");
  if (COMPARE_FRAME.test(s)) return fail("comparison frame puts the subject second");
  if (nums.length !== 2) return fail("needs exactly two cited values");
  if (hits.some((h) => h.index < nums[0]!.end || h.index > nums[1]!.index)) return fail("the comparative must sit between the two values");
  const [a, b] = [sources[0]!, sources[1]!];
  if (![...a].some((x) => [...b].some((y) => x !== y))) return fail("the two values must come from two different entries");
  const ok = g.length ? nums[0]!.value > nums[1]!.value : nums[0]!.value < nums[1]!.value;
  if (!ok) fail("direction contradicts the values");
}

/** A literal token (table id, period, quarter, denominator ...) must appear in a cited entry. A key ending in ":" (no
 *  unit class, no year) matches any entry key with that prefix (R3-U2, R3-U3). A legend matches when its numbers are all
 *  in a cited legend with the same median ("(median 50)" against "(0–100, median 50)"). */
function literalOk(lit: string, have: Set<string>): boolean {
  // Legends compare exactly (R5-6); the one allowance is a bare "(median N)" against a legend with that median.
  const medianOnly = /^legend:(\d+)\|\1$/.exec(lit);
  if (medianOnly) return [...have].some((k) => k.startsWith("legend:") && k.endsWith(`|${medianOnly[1]}`));
  return lit.endsWith(":") ? [...have].some((k) => k.startsWith(lit)) : have.has(lit);
}
/** A card denominator with no unit word is per population (R4-5: atlas per-N measures without a unit are per person). */
const entryLiterals = (e: Entry) =>
  [...mask(e.text).literals].map((k) => (e.kind === "card" && /^den:[\d.]+:$/.test(k) ? `${k}pop` : k));
/** Plain years in an entry are quotable as years, never as compared values (R5-6). Years of a card's value segment,
 *  title and vintage may stand next to a value; years found only in its source or note ("2011-vintage CMA definition",
 *  "population 2025") may not, since they would read as the value's year (final review A3). Other entries: whole text. */
const YEAR = /(?<!\d)(?:19|20)\d\d(?!\d)/g;
const yearSet = (texts: string[]) => new Set(texts.flatMap((t) => [...t.matchAll(YEAR)].map((m) => Number(m[0]))));
const valueYears = (e: Entry) => yearSet([mask(e.kind === "card" ? valueSegment(e) : e.text).text, e.title, e.vintage ?? ""]);
const noteYears = (e: Entry) => yearSet(e.kind === "card" ? [mask(e.text.slice(valueSegment(e).length)).text] : []);
/** "2024-10-11": the year of a period literal, which literalOk checks whole against the entry. */
const PERIOD_REST = /^-(?:0[1-9]|1[0-2])(?![\d])/;

/** Denominator keys ("den:100000:pop") of a card's value segment; a card denominator with no unit is per population. */
const cardDens = (e: Entry) => [...mask(valueSegment(e)).literals].filter((k) => k.startsWith("den:"))
  .map((k) => (/^den:[\d.]+:$/.test(k) ? `${k}pop` : k));
/** Does the sentence state one of these denominators: same N, and the same class unless the sentence gives none? */
const statesDen = (sentenceKeys: string[], want: string[]) => want.some((w) => {
  const [, wn, wc] = w.split(":");
  return sentenceKeys.some((k) => { const [, n, c] = k.split(":"); return n === wn && (c === "" || c === wc); });
});
/** An unknown unit token must be a word of a cited entry, case-sensitively ("MM" is not "mm"). */
/** "F10" for the 10 in "(FSA, F10)": one to four letters glued before a plain whole number, else null. */
const idToken = (text: string, n: Num): string | null => {
  if (n.scale !== 1 || n.dec !== 0 || n.base < 0 || n.raw.includes(",") || n.raw.includes(".")) return null;
  const m = /(?<![\p{L}\p{N}_])\p{L}{1,4}$/u.exec(text.slice(0, n.index));
  return m ? m[0] + n.raw : null;
};
const hasToken = (tok: string, text: string) => new RegExp(`(?<![\\p{L}\\p{N}])${esc(tok)}(?![\\p{L}\\p{N}])`, "u").test(text);

/** True when position `i` of a policy text sits on a table line (cells joined by " | ", one line per table). */
function inTableRow(text: string, i: number): boolean {
  const start = text.lastIndexOf("\n", i - 1) + 1;
  const end = text.indexOf("\n", i);
  return text.slice(start, end < 0 ? text.length : end).includes(" | ");
}

export function check(answer: string, lang: Lang, given: Map<string, Entry>): Failure[] {
  const f: Failure[] = [];
  const raw = answer.trim();
  if (!raw || raw === "NO_ANSWER") return [{ rule: 1, detail: "no answer text" }];
  const startsWithList = new RegExp(LIST_MARKER.source, "u").test(raw);   // a list item is never framing (R4-4)
  const text = raw.replace(LIST_MARKER, (m) => " ".repeat(m.length));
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
    if (!first || startsWithList || /\d/.test(s) || hits || words(s) > FRAMING_MAX_WORDS) f.push({ rule: 1, detail: `uncited text: ${s.slice(0, 60)}` });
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
    // Only a card's value segment holds quotable numbers; its source and note numbers are literal tokens (R4-6).
    const pool = entries.filter((e) => !isNa(e) || e.measure === "chain").flatMap((e) => {
      const seg = valueSegment(e);
      return extractNumbers(seg, e.lang).map((n) => ({ n, entry: e, label: e.kind === "card" ? seg : undefined }));
    });
    const have = new Set(entries.flatMap(entryLiterals));
    const lits = mask(claim).literals;
    for (const lit of lits) if (!literalOk(lit, have)) f.push({ rule: 2, detail: `${lit} not in cited entries` });
    const dens = [...lits].filter((k) => k.startsWith("den:"));
    const claimNums = extractNumbers(claim, lang, { answer: true });
    const hasValue = claimNums.some((n) => !isYear(n));
    const figures: { raw: string; index: number; cards: Entry[] }[] = [];
    const dropped = new Set<string>();
    for (const n of claimNums) {
      if (n.glued) { f.push({ rule: 2, detail: `unknown unit glued to ${n.raw}` }); continue; }
      // An id with letters before its digits ("F10", "B4") is not a figure when a cited entry has the same token
      // (live evaluation 2026-12-07: "population-weighted FSA, F10" quoted from a card's note failed as "10").
      const id = idToken(claim, n);
      if (id && entries.some((e) => hasToken(id, e.text))) continue;
      if (n.unit && !entries.some((e) => hasToken(n.unit!, e.text))) { f.push({ rule: 2, detail: `unknown unit "${n.unit}" after ${n.raw}` }); continue; }
      // The label-scale and percent-label allowances are for cards only; a policy number must carry its own (R2-M4).
      const hits = pool.filter((p) => sameNumber(n, p.n, p.label));
      // Prefer the hit whose ≈ matches the answer's, so identical digits with and without ≈ resolve fairly.
      const hit = hits.find((p) => p.n.approx === n.approx) ?? hits[0];
      if (!hit && isYear(n)) {
        if (entries.some((e) => valueYears(e).has(n.base)) || PERIOD_REST.test(claim.slice(n.end))) continue;
        if (!hasValue && entries.some((e) => noteYears(e).has(n.base))) continue;
      }
      if (!hit) { f.push({ rule: 2, detail: `number ${n.raw} not in cited entries` }); continue; }
      // A policy table is one " | " line with no column headings or units beside each cell, so a cell value cannot be
      // quoted with its meaning (live evaluation 2026-12-06: "65, 107, 126 et 298" gave a five-year total as a fourth
      // yearly amount, without "millions of dollars"). A number found only in table cells sends the answer to sources.
      if (!isYear(n) && hits.every((p) => p.entry.kind === "policy" && inTableRow(p.entry.text, p.n.index))) {
        f.push({ rule: 2, detail: `number ${n.raw} only in a table row of the cited policy text` });
        continue;
      }
      const cards = hits.filter((p) => p.entry.kind === "card").map((p) => p.entry);
      if (!isYear(n) && cards.length) {
        figures.push({ raw: n.raw, index: n.index, cards });
        // A card value with a denominator keeps it: same N and class (final review A2).
        const need = cards.map(cardDens);
        if (need.every((d) => d.length && !statesDen(dens, d))) dropped.add(cards[0]!.id);
      }
      // ≈ is judged per number from the entry text (formatMetric puts it on the estimated value only).
      if (hit.n.approx && !n.approx) f.push({ rule: 3, detail: `≈ dropped on ${n.raw}` });
    }
    for (const id of dropped) f.push({ rule: 2, detail: `denominator dropped or changed for ${id}` });
    for (const d of misattributed(claim, entries, figures)) f.push({ rule: 2, detail: d });
    lexical(claim, lang, entries, f, true);
    comparison(claim, lang, entries, pool, f);
  });
  return f;
}
