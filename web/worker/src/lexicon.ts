// Word lists and phrase tests used by the checker (spec §4 rules 3-4; fix1 C4/C5/I1-I3), and the card-stated
// exemptions (R2-I5, R3-E1, R4-3, R5-4). Rank, comparison and trend vocabulary lives in claims.ts. No I/O.
import { B0, B1, W } from "./claims";
import { bodyText, esc } from "./entry";
import { norm } from "./tokens";
import type { Entry, Lang } from "./types";

export const EXACT = W("measured|exact(?:ly)?|precise(?:ly)?|official(?:ly)?|actual(?:ly)?|confirmed|observed|" +
  "mesur[ée]e?s?|exacte?s?|exactement|précisément|officiel(?:le)?s?|r[ée]el(?:le)?s?|confirm[ée]e?s?|observ[ée]e?s?");
export const ZERO = new RegExp(`${B0}(?:pas d['’]|(?:zero|none|nothing|nil|no|z[ée]ro|aucune?|nulle?|rien|néant|pas de)${B1})`, "iu");
/** Time phrases the cards themselves use ("most recent", "first nine months"); allowed everywhere. */
const TIME = W("most recent|latest available|last updated|first\\s+\\p{L}+\\s+months|plus\\s+récente?s?|" +
  "dernière mise à jour|premiers\\s+\\p{L}+\\s+mois");
export const stripTime = (s: string) => s.replace(new RegExp(TIME.source, "giu"), (m) => " ".repeat(m.length));

const UNAVAILABLE = /no data|not available|n\/a|pas de données|aucune donnée|non disponible|n\.d\.|s\.o\.|unavailable/i;
export const statesUnavailable = (s: string) => UNAVAILABLE.test(s);

const NUMWORDS: Record<Lang, string> = {
  en: "zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|" +
    "eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundreds?|thousands?|millions?|billions?|trillions?|" +
    "half|quarter|third|twice|double|triple|dozens?",
  fr: "z[ée]ro|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze|treize|quatorze|quinze|seize|vingt|trente|" +
    "quarante|cinquante|soixante|quatre-vingts?|cents?|centaines?|mille|milliers?|millions?|milliards?|billions?|moitié|quart|" +
    "tiers|double|triple|douzaine|dizaines?",
};
export const numberWords = (s: string, lang: Lang): string[] =>
  [...s.matchAll(new RegExp(`${B0}(?:${NUMWORDS[lang]})${B1}`, "giu"))].map((m) => m[0].toLowerCase());

/** Any non-ASCII decimal digit, any other numeric character (vulgar fractions, circled digits, superscripts, Roman
 *  numeral characters: \p{No}, \p{Nl}), or a Roman-numeral year such as MMXXII. */
const ODD_NUMERAL = new RegExp(`(?![0-9])\\p{Nd}|[\\p{No}\\p{Nl}]|${B0}M{1,3}(?=[CDXLVI])(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})${B1}`, "u");
export const hasOddNumeral = (s: string) => ODD_NUMERAL.test(s);

/** A hit of `re` extended by the next word ("top 10%", "ahead of the", "first-time"): the phrase a card must itself
 *  state to exempt it (R2-I5). `hasNext` is false when punctuation or the end follows: such a hit is never exempt (R3-E1).
 *  `index` is where the hit starts in the tested string. */
export interface Hit { phrase: string; hasNext: boolean; index: number; }
export const phrases = (re: RegExp, s: string): Hit[] =>
  [...s.matchAll(new RegExp(re.source, re.flags.includes("g") ? re.flags : re.flags + "g"))].map((m) => {
    const next = /^(-|\s+)([\p{L}\p{N}%][\p{L}\p{N}%'’-]*)/u.exec(s.slice(m.index + m[0].length));
    return next ? { phrase: m[0] + (next[1] === "-" ? "-" : " ") + next[2]!.replace(/-+$/, ""), hasNext: true, index: m.index }
      : { phrase: m[0], hasNext: false, index: m.index };
  });

// The subject a card ties a phrase to (R4-3): up to SUBJECT_WORDS words before the phrase in the entry, back to the
// nearest punctuation, articles dropped, one copula/auxiliary directly before the phrase dropped.
const SUBJECT_WORDS = 3;
const ARTICLE = /^(?:the|a|an|le|la|les|un|une|des)$/;
const COPULA = /^(?:is|are|was|were|remains|stays|est|sont|était|reste)$/;
function subject(before: string, stopAtPunct: boolean): string[] {
  const t = stopAtPunct ? before.split(/[.,;:!?()[\]«»"]/u).pop()! : before;
  const w = t.split(/[^\p{L}\p{N}%'’-]+/u).filter((x) => x && !ARTICLE.test(x));
  if (w.length && COPULA.test(w[w.length - 1]!)) w.pop();
  return w;
}

/** The subjects (see subject()) each cited entry body puts before this hit's phrase. Phrases with an EMPTY subject
 *  (at the start, or right after punctuation, e.g. "Strong: above 60.") never count (R5-4). When the sentence cites a
 *  card, method and policy passages do not count either: they describe the method, not this place (R5-4). */
function subjectsOf(h: Hit, entries: Entry[]): string[][] {
  // A hit followed by punctuation or the end (no next word) is exempt only where the entry's phrase also ends there and
  // at least two subject words tie it ("dans le 10 % le plus cité (%)"); "was first." stays unexempt (R3-E1).
  const end = h.hasNext ? B1 : "(?=\\s*(?:$|[^\\s\\p{L}\\p{N}%]))";
  const minSubject = h.hasNext ? 1 : 2;
  const want = new RegExp(`${B0}${esc(norm(h.phrase))}${end}`, "giu");
  const pool = entries.some((e) => e.kind === "card") ? entries.filter((e) => e.kind === "card") : entries;
  const out: string[][] = [];
  for (const e of pool) {
    const t = norm(bodyText(e));
    for (const m of t.matchAll(want)) {
      const theirs = subject(t.slice(0, m.index), true).slice(-SUBJECT_WORDS);
      if (theirs.length >= minSubject) out.push(theirs);
    }
  }
  return out;
}

/** Is this hit stated by a cited entry, tied to the same subject (R2-I5, R3-E1, R4-3, R5-4)? The phrase must be in an
 *  entry body (not heading or title), and the words the entry puts before it (its subject) must be the words directly
 *  before the hit in the answer, allowing one copula between ("Science is ahead of startups"). `sentence` is the answer
 *  text the hit's index refers to. */
export function stated(h: Hit, entries: Entry[], sentence: string): boolean {
  const mine = subject(norm(sentence.slice(0, h.index)), false);
  return subjectsOf(h, entries).some((theirs) => {
    const tail = mine.slice(mine.length - theirs.length);
    return theirs.length <= mine.length && theirs.every((x, i) => x === tail[i]);
  });
}

/** Is the exact phrase (hit + next word) in a cited entry body, with a non-empty subject there? For ratio and trend
 *  verbs (R4-2, R5-4): the subject need not match, since policy passages describe planned changes in their own words. */
export const statedPhrase = (h: Hit, entries: Entry[]): boolean => subjectsOf(h, entries).length > 0;

/** True when the phrase appears (case, separators normalised, whole words) in any of the texts. */
export const appearsIn = (phrase: string, texts: string[]): boolean => {
  const re = new RegExp(`${B0}${esc(norm(phrase))}${B1}`, "iu");
  return texts.some((t) => re.test(norm(t)));
};
