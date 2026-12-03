// Word stems and phrase tests used by the checker (spec §4 rules 3-5; fix1 C4/C5/I1-I3, fix4 R4-1..R4-3). No I/O.
// Round-4 principle: stems that close a class of inflections, not lists of surface forms.
import { bodyText, esc } from "./entry";
import { norm } from "./tokens";
import type { Entry, Lang } from "./types";

// JavaScript's \b is ASCII-only even with the u flag ("élevé," has no \b after é), so word edges use Unicode lookarounds.
const B0 = "(?<![\\p{L}\\p{N}])";
const B1 = "(?![\\p{L}\\p{N}])";
const W = (alt: string) => new RegExp(`${B0}(?:${alt})${B1}`, "iu");
const L = "\\p{L}*";   // the rest of a stem's word

export const EXACT = W("measured|exact(?:ly)?|precise(?:ly)?|official(?:ly)?|actual(?:ly)?|confirmed|observed|" +
  "mesur[ée]e?s?|exacte?s?|exactement|précisément|officiel(?:le)?s?|r[ée]el(?:le)?s?|confirm[ée]e?s?|observ[ée]e?s?");
export const ZERO = new RegExp(`${B0}(?:pas d['’]|(?:zero|none|nothing|nil|no|z[ée]ro|aucune?|nulle?|rien|néant|pas de)${B1})`, "iu");
// Ranks: superlatives and ordinals (R2-I4). FR "le/la/les plus <adj>" is a superlative; "plus <adj> que" is a comparative.
export const SUPERLATIVE = W("highest|lowest|most|least|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|" +
  "twelfth|\\d+(?:st|nd|rd|th)|last|top|leading|largest|smallest|best|worst|ranks?|ranked|" +
  "(?:le|la|les|l['’])\\s+plus\\s+(?:élevée?s?|faibles?|bas(?:se)?s?|grande?s?|petite?s?)|" +
  "premi(?:er|ère)s?|seconde?s?|(?:deux|trois|quatr|cinqu|six|sept|huit|neuv|dix)i[èe]mes?|\\d+(?:er|re|e|[èe]me)|" +
  "derni(?:er|ère)s?|meilleure?s?|pire|classée?s?|rang");

// Comparatives by stem, with direction (R4-1). Gapped forms ("more research than", "plus ... que") are caught.
// "out-" verbs (outpace, outrank, outshine, outgrow ...) are one class: any "out" word except the common nouns and
// adjectives that start the same way.
const OUT_VERB = "out(?!come|put|side|look|line|reach|lier|standing|let|break|door|fit|sourc|law|rage|right|set|skirt|" +
  "post|patient|bound|cast|dated|going|spoken|ward|er|most|age|flow|ta|cry|landish)\\p{L}{3,}";
export const GREATER = W(`${OUT_VERB}|exceed${L}|surpass${L}|overtak${L}|overtook|overshadow${L}|dominat${L}|beat(?:s|ing)?|` +
  `leads?|led|top(?:s|ped|ping)|dwarf${L}|eclips${L}|ahead of|above|higher|greater|larger|bigger|richer|stronger|faster|` +
  "more[^.]{0,40}?than|" +
  `devanc${L}|dépass${L}|exc[èé]d${L}|distanc${L}|en tête|supérieur${L}|au-dessus|` +
  "plus(?!\\s+(?:bas|basse|bass?es|faibles?|petite?s?))[^.]{0,40}?que");
export const LESSER = W(`trail${L}|lag${L}|underperform${L}|short of|behind|below|lower|smaller|poorer|weaker|slower|(?:less|fewer)[^.]{0,40}?than|` +
  `inférieur${L}|en dessous|derrière|à la traîne|moins[^.]{0,40}?que|plus\\s+(?:bas(?:se)?s?|faibles?|petite?s?)\\s+que`);
/** Any other "<word>er than" is a comparison of unknown direction (R4-1); "other than", "rather than" are not. */
export const UNKNOWN_CMP = W("(?!(?:oth|rath|high|great|larg|bigg|rich|strong|fast|low|small|poor|weak|slow|few)er\\s)\\p{L}+er\\s+than");
export const RATIO = W("twice|double|half|moitié");
/** Words that put the compared item before the subject ("Compared with A, B is higher"): the subject-first direction rule
 *  cannot be applied, so a comparison with one of these fails (found in round-4 probing). */
export const COMPARE_FRAME = W(`compar${L}|relative to|versus|vs\\.?|unlike|against|whereas|while|par rapport|` +
  "contrairement|face à|alors que|tandis que");

/** Ratio verbs are computed claims (R3-C5, R4-2): rule 2 unless the exact phrase (hit + next word) is in a cited entry.
 *  "\d+-fold" is never exempt through its bare digit. */
export const RATIO_VERB = W(`doubl${L}|tripl${L}|quadrupl${L}|halv${L}|\\p{L}*fold|\\d+-fold|d[ée]cupl${L}|` +
  `multipli${L}\\s+(?:par|by)|de moitié`);
/** Trend verbs (R4-2): a change over time, which no card states (cards show one period). Rule 5 unless the exact phrase
 *  is in a cited entry (policy passages may describe increases). */
export const TREND = W(`grew|grow(?:s|ing|th)?\\s+to|rose|ris(?:e|es|en|ing)|fell|fall(?:s|en|ing)?|declin${L}|increas${L}|` +
  `decreas${L}|jump${L}|dropp${L}|drops?|climb${L}|surg${L}|soar${L}|plung${L}|shrank|shrunk|shrink${L}|expand${L}\\s+to|` +
  `contract${L}\\s+to|augment${L}|diminu${L}|baiss${L}|hauss${L}|progress${L}|recul${L}|croissance\\s+de|a\\s+crû|` +
  `chut${L}|grimp${L}`);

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

/** Is this hit stated by a cited entry, tied to the same subject (R2-I5, R3-E1, R4-3)? The phrase must be in an entry
 *  body (not heading or title), and the words the entry puts before it (its subject) must be the words directly before
 *  the hit in the answer, allowing one copula between ("Science is ahead of startups"). `sentence` is the answer text the
 *  hit's index refers to. */
export function stated(h: Hit, entries: Entry[], sentence: string): boolean {
  if (!h.hasNext) return false;
  const want = esc(norm(h.phrase));
  const mine = subject(norm(sentence.slice(0, h.index)), false);
  for (const e of entries) {
    const t = norm(bodyText(e));
    for (const m of t.matchAll(new RegExp(`${B0}${want}${B1}`, "giu"))) {
      const theirs = subject(t.slice(0, m.index), true).slice(-SUBJECT_WORDS);
      const tail = mine.slice(mine.length - theirs.length);
      if (theirs.length <= mine.length && theirs.every((x, i) => x === tail[i])) return true;
    }
  }
  return false;
}

/** Is the exact phrase (hit + next word) in a cited entry body? For ratio and trend verbs (R4-2). */
export const statedPhrase = (h: Hit, entries: Entry[]): boolean => h.hasNext && appearsIn(h.phrase, entries.map(bodyText));

/** True when the phrase appears (case, separators normalised, whole words) in any of the texts. */
export const appearsIn = (phrase: string, texts: string[]): boolean => {
  const re = new RegExp(`${B0}${esc(norm(phrase))}${B1}`, "iu");
  return texts.some((t) => re.test(norm(t)));
};
