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
    "eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundreds?|thousands?|millions?|billions?|" +
    "half|quarter|third|twice|double|triple|dozens?",
  fr: "z[ée]ro|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze|treize|quatorze|quinze|seize|vingt|trente|" +
    "quarante|cinquante|soixante|quatre-vingts?|cents?|centaines?|mille|milliers?|millions?|milliards?|moitié|quart|" +
    "tiers|double|triple|douzaine|dizaines?",
};
export const numberWords = (s: string, lang: Lang): string[] =>
  [...s.matchAll(new RegExp(`${B0}(?:${NUMWORDS[lang]})${B1}`, "giu"))].map((m) => m[0].toLowerCase());

/** Any non-ASCII decimal digit, any other numeric character (vulgar fractions, circled digits, superscripts, Roman
 *  numeral characters: \p{No}, \p{Nl}), or a Roman-numeral year such as MMXXII. */
const ODD_NUMERAL = new RegExp(`(?![0-9])\\p{Nd}|[\\p{No}\\p{Nl}]|${B0}M{1,3}(?=[CDXLVI])(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})${B1}`, "u");
export const hasOddNumeral = (s: string) => ODD_NUMERAL.test(s);

/** Each hit of `re` in `s`, extended by the next word ("top 10%", "ahead of the", "first-time"): the unit a card must
 *  itself state to exempt it (R2-I5). */
export const phrases = (re: RegExp, s: string): string[] =>
  [...s.matchAll(new RegExp(re.source, re.flags.includes("g") ? re.flags : re.flags + "g"))].map((m) => {
    const next = /^(-|\s+)([\p{L}\p{N}%][\p{L}\p{N}%'’-]*)/u.exec(s.slice(m.index + m[0].length));
    return next ? m[0] + (next[1] === "-" ? "-" : " ") + next[2]!.replace(/-+$/, "") : m[0];
  });

/** An entry's text without its title and, for cards, its place-name heading (up to the first sentence end that is not an
 *  abbreviation), so a place name like "Lower Mainland" cannot exempt "lower". */
export function bodyText(e: Entry): string {
  let t = e.title ? e.text.split(e.title).join(" ") : e.text;
  if (e.kind === "card") {
    const re = /\.\s/g;
    for (let m = re.exec(t); m; m = re.exec(t))
      if (!/(?:^|\s)(?:St|Ste|Mt|Dr|No|Inc|Ltd|Co|Mme)$/.test(t.slice(0, m.index))) { t = t.slice(m.index + 1); break; }
  }
  return t;
}

const esc = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
/** True when the phrase appears (case, separators normalised, whole words) in any of the texts. */
export const appearsIn = (phrase: string, texts: string[]): boolean => {
  const re = new RegExp(`${B0}${esc(norm(phrase))}${B1}`, "iu");
  return texts.some((t) => re.test(norm(t)));
};
