// Word lists and phrase tests used by the checker (spec §4 rules 3-5, fix1 C4/C5/I1-I3). No I/O.
import { norm } from "./tokens";
import type { Entry, Lang } from "./types";

// JavaScript's \b is ASCII-only even with the u flag ("élevé," has no \b after é), so word edges use Unicode lookarounds.
const B0 = "(?<![\\p{L}\\p{N}])";
const B1 = "(?![\\p{L}\\p{N}])";
const W = (alt: string) => new RegExp(`${B0}(?:${alt})${B1}`, "iu");

export const EXACT = W("measured|exact(?:ly)?|precise(?:ly)?|official(?:ly)?|actual(?:ly)?|confirmed|observed|" +
  "mesur[ée]e?s?|exacte?s?|exactement|précisément|officiel(?:le)?s?|r[ée]el(?:le)?s?|confirm[ée]e?s?|observ[ée]e?s?");
export const ZERO = new RegExp(`${B0}(?:pas d['’]|(?:zero|none|nothing|nil|no|z[ée]ro|aucune?|nulle?|rien|néant|pas de)${B1})`, "iu");
// Ranks: superlatives and ordinals (R2-I4). FR "le/la/les plus <adj>" is a superlative; "plus <adj> que" is a comparative.
export const SUPERLATIVE = W("highest|lowest|most|least|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|" +
  "twelfth|\\d+(?:st|nd|rd|th)|last|top|leading|largest|smallest|best|worst|ranks?|ranked|" +
  "(?:le|la|les|l['’])\\s+plus\\s+(?:élevée?s?|faibles?|bas(?:se)?s?|grande?s?|petite?s?)|" +
  "premi(?:er|ère)s?|seconde?s?|(?:deux|trois|quatr|cinqu|six|sept|huit|neuv|dix)i[èe]mes?|\\d+(?:er|re|e|[èe]me)|" +
  "derni(?:er|ère)s?|meilleure?s?|pire|classée?s?|rang");
// Comparatives, by direction. Gapped forms ("more research than", "plus ... que") are caught.
export const GREATER = W("(?:more|larger)[^.]{0,40}?than|higher|greater|larger|exceeds?|outpaces?|surpass(?:es)?|above|ahead of|" +
  "plus(?!\\s+(?:bas|basse|bass?es|faibles?|petite?s?))[^.]{0,40}?que|supérieure?s?|au-dessus|devance|dépasse");
export const LESSER = W("(?:less|fewer)[^.]{0,40}?than|lower|smaller|trails?|below|behind|" +
  "plus\\s+(?:bas(?:se)?s?|faibles?|petite?s?)\\s+que|moins[^.]{0,40}?que|inférieure?s?|en dessous");
export const RATIO = W("twice|double|half|moitié|en tête");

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

/** Ratio verbs are computed claims (R3-C5): rule 2 unless the exact phrase is in a cited entry. */
export const RATIO_VERB = W("doubled|tripled|quadrupled|halved|(?:two|three|four|five|six|seven|eight|nine|ten)fold|\\d+-?fold|" +
  "multiplied by|doubl[ée]e?s?|tripl[ée]e?s?|quadrupl[ée]e?s?|d[ée]cupl[ée]e?s?|réduit(?:e)?s? de moitié|multipli[ée]e?s? par");

/** A hit of `re` extended by the next word ("top 10%", "ahead of the", "first-time"): the phrase a card must itself
 *  state to exempt it (R2-I5). `hasNext` is false when punctuation or the end follows: such a hit is never exempt (R3-E1). */
export interface Hit { phrase: string; hasNext: boolean; }
export const phrases = (re: RegExp, s: string): Hit[] =>
  [...s.matchAll(new RegExp(re.source, re.flags.includes("g") ? re.flags : re.flags + "g"))].map((m) => {
    const next = /^(-|\s+)([\p{L}\p{N}%][\p{L}\p{N}%'’-]*)/u.exec(s.slice(m.index + m[0].length));
    return next ? { phrase: m[0] + (next[1] === "-" ? "-" : " ") + next[2]!.replace(/-+$/, ""), hasNext: true } : { phrase: m[0], hasNext: false };
  });

const ABBREV = /(?:^|[\s-])(?:St|Ste|Mt|Dr|No|Inc|Ltd|Co|Mme)$/;
/** Splits an entry into its place-name heading (cards only: up to the first sentence end that is not an abbreviation)
 *  and the rest. The title field is removed from both. */
export function splitEntry(e: Entry): { heading: string; body: string } {
  const t = e.title ? e.text.split(e.title).join(" ") : e.text;
  if (e.kind === "card") {
    const re = /\.\s/g;
    for (let m = re.exec(t); m; m = re.exec(t))
      if (!ABBREV.test(t.slice(0, m.index))) return { heading: t.slice(0, m.index), body: t.slice(m.index + 1) };
  }
  return { heading: "", body: t };
}
export const bodyText = (e: Entry): string => splitEntry(e).body;

/** Place names are not claims (R3-S3): blank each cited entry's place name (and title's place part) out of an answer
 *  sentence, same length, before rank / comparative / ordinal tests. */
export function stripPlaces(s: string, entries: Entry[]): string {
  let out = s;
  for (const e of entries) {
    const names = [splitEntry(e).heading.split(" (")[0], e.title.split(" — ")[0]?.split(" (")[0]];
    for (const n of names)
      if (n && n.trim().length > 2) out = out.replace(new RegExp(esc(n.trim()), "giu"), (m) => " ".repeat(m.length));
  }
  return out;
}

/** Is this hit stated by a cited entry (R2-I5, R3-E1, R3-E2)? The phrase must be in an entry body (not heading or title)
 *  and, when a word precedes it there, that word must also be in the answer sentence (the subject the card ties it to). */
export function stated(h: Hit, entries: Entry[], sentence: string): boolean {
  if (!h.hasNext) return false;
  const want = esc(norm(h.phrase));
  const words = new Set(norm(sentence).split(/[^\p{L}\p{N}%]+/u));
  for (const e of entries) {
    const t = norm(bodyText(e));
    for (const m of t.matchAll(new RegExp(`${B0}${want}${B1}`, "giu"))) {
      const prev = /([\p{L}\p{N}%'’-]+)\s+$/u.exec(t.slice(0, m.index));
      if (!prev || words.has(prev[1]!)) return true;
    }
  }
  return false;
}
const esc = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
/** True when the phrase appears (case, separators normalised, whole words) in any of the texts. */
export const appearsIn = (phrase: string, texts: string[]): boolean => {
  const re = new RegExp(`${B0}${esc(norm(phrase))}${B1}`, "iu");
  return texts.some((t) => re.test(norm(t)));
};
