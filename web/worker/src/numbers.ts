import { mask, SEP } from "./tokens";
import type { Lang } from "./types";

export interface Num {
  value: number; base: number; scale: number; approx: boolean; raw: string; index: number;
  end: number;           // index just past the number and its scale word
  dec: number;           // decimal places as written
  glued: boolean;        // an unknown letter run is glued to the number ("9,719xyz")
  unit: string | null;   // an unknown short unit token after the number ("T", "MM", "bil.")
  pct: boolean;          // followed by "%" or "pour cent"
}

// FR group separators: regular space, NO-BREAK SPACE (U+00A0, what Intl fr-CA emits) and NARROW NO-BREAK SPACE (U+202F),
// written as escapes in strings (see tokens.ts SEP). A separator joins a group only when exactly three digits follow and
// then a non-digit, so "21 2026" is two numbers. JavaScript's \s covers all three spaces.
const NUM: Record<Lang, string> = {
  en: "(\\d{1,3}(?:,\\d{3}(?!\\d))+|\\d+)(\\.\\d+)?",
  fr: `(\\d{1,3}(?:${SEP}\\d{3}(?!\\d))+|\\d+)(,\\d+)?`,
};
// Scale spellings right after a number (R2-C1, R3-C1, fix4 minor): any run of spaces on one line (incl. U+00A0, U+202F,
// U+2009: JavaScript's \s covers them); words may also be hyphenated ("$1-billion", "1-milliard"; U+2011 is read as "-"
// by mask()). After a currency-prefixed number, lower-case "b" and "m" are scales too ("$21m", "$21b").
const SP = "[^\\S\\n]*";
const CASED = new RegExp(`^${SP}(Mds|Md\\$?|M\\$?|G\\$?|T\\$|[kKB])(?![\\p{L}\\p{N}])`, "u");
const WORD = new RegExp(`^(?:-|${SP})(mn|mln|bn|tn|thousand|mille|millions?|billions?|milliards?|trillions?)(?![\\p{L}\\p{N}])`, "iu");
const CURRENCY_SCALE = new RegExp(`^${SP}([bm])(?![\\p{L}\\p{N}])`, "u");
const SCALE: Record<string, number> = { k: 1e3, thousand: 1e3, mille: 1e3, m: 1e6, "m$": 1e6, mn: 1e6, mln: 1e6, million: 1e6, millions: 1e6,
  md: 1e9, mds: 1e9, "md$": 1e9, b: 1e9, g: 1e9, "g$": 1e9, bn: 1e9, billion: 1e9, billions: 1e9, milliard: 1e9, milliards: 1e9,
  "t$": 1e12, tn: 1e12, trillion: 1e12, trillions: 1e12 };
// French "billion" is 10^12 (R3-C3).
const scaleOf = (token: string, lang: Lang) => {
  const t = token.toLowerCase();
  return lang === "fr" && (t === "billion" || t === "billions") ? 1e12 : SCALE[t] ?? 1;
};
const ORDINAL = /^(?:st|nd|rd|th|er|re|e|[èe]me)(?![\p{L}\p{N}])/u;
// Unknown short unit tokens (R3-C2): 1-3 capitals (optional "$") or 1-4 letters and a full stop, but not these.
const SHORT_UNIT = /^[^\S\n]*(?:([A-Z]{1,3})\$?(?![\p{L}\p{N}])|(\p{L}{1,4}\.)(?!\p{L}))/u;
const ALLOWED_UNIT = new Set(["hab.", "pop.", "p.", "km."]);
const PCT = new RegExp(`^${SP}(?:%|pour cent|per cent|percent)`, "iu");
const MINUS_WORD = /(?:minus|negative|n[ée]gati(?:f|ve)s?(?:\s+de)?)\s+$/iu;
const CURRENCY = "$€£¥";
const DASHES = "-–—−";

/** Where a minus sign or sign word before the number at `start` begins, or -1 (R3-C4). A dash is a minus only when
 *  attached to the number (or to a currency symbol attached to it), preceded by start, space, "(", ":" or "/", and not by
 *  a digit (range). A dash followed by a space is never a sign. French "moins" is not a sign. Accounting parentheses
 *  "($21 million)" are NOT read as negatives (known limitation). */
function signStart(text: string, start: number): number {
  const j = start > 0 && CURRENCY.includes(text[start - 1]!) ? start - 1 : start;
  const w = MINUS_WORD.exec(text.slice(Math.max(0, j - 20), j));
  if (w) return j - w[0].length;
  const k = j - 1;
  if (k < 0 || !DASHES.includes(text[k]!)) return -1;
  if (j === start && k > 0 && CURRENCY.includes(text[k - 1]!) && !/\d/.test(text[k - 2] ?? "")) return k - 1;   // "$-21"
  if (k > 0 && !/[\s(:/]/.test(text[k - 1]!)) return -1;
  if (/\d/.test(text.slice(0, k).trimEnd().slice(-1))) return -1;
  return k;
}

/** Quotable numbers in text. Structured fragments (table ids, periods, quarters, section refs, denominators, legends) are
 *  masked first (tokens.ts). Entry text skips digits glued to a letter, "_" or ":" (ids); the answer side
 *  ({answer:true}) does not, so "CAD99,999" and "GDP:99,999" are checked. */
export function extractNumbers(source: string, lang: Lang, opts: { answer?: boolean } = {}): Num[] {
  const text = mask(source).text;
  const out: Num[] = [];
  const answer = !!opts.answer;
  const re = new RegExp(NUM[lang], "gu");
  for (let m = re.exec(text); m; m = re.exec(text)) {
    const sIdx = signStart(text, m.index);
    const start = sIdx >= 0 ? sIdx : m.index;
    const prev = text[start - 1] ?? "";
    if (!answer && /[\p{L}_:]/u.test(prev)) continue;
    const int = m[1]!.replace(new RegExp(SEP + "|,", "g"), "");
    const frac = (m[2] ?? "").replace(",", ".");
    const base = Number(int + frac) * (sIdx >= 0 ? -1 : 1);
    const after = text.slice(m.index + m[0].length);
    const currency = CURRENCY.includes(text[m.index - 1] ?? "") || /[$€£¥][-–—−]$/.test(text.slice(0, m.index));
    const s = CASED.exec(after) ?? WORD.exec(after) ?? (currency ? CURRENCY_SCALE.exec(after) : null);
    const scale = s ? scaleOf(s[1]!, lang) : 1;
    const end = m.index + m[0].length + (s ? s[0].length : 0);
    const glued = !s && /^\p{L}/u.test(after) && !ORDINAL.test(after);
    const su = !s && !glued ? SHORT_UNIT.exec(after) : null;
    const tok = su ? (su[1] ?? su[2]!) : null;
    const unit = tok && !ALLOWED_UNIT.has(tok.toLowerCase()) ? tok : null;
    const approx = /≈\s*\$?\s*$/.test(text.slice(Math.max(0, start - 4), start));
    out.push({ value: base * scale, base, scale, approx, raw: text.slice(start, end).trim(), index: start, end, glued, unit,
      dec: frac ? frac.length - 1 : 0, pct: PCT.test(text.slice(end)) });
  }
  return out;
}

export const isYear = (n: Num) => n.scale === 1 && n.dec === 0 && /^\d{4}$/.test(n.raw) && n.base >= 1900 && n.base <= 2100;

const SCALE_WORD: Record<number, RegExp> = {
  1e3: /(?<![\p{L}\p{N}])(?:thousands?|milliers?|mille)(?![\p{L}\p{N}])/iu,
  1e6: /(?<![\p{L}\p{N}])millions?(?![\p{L}\p{N}])/iu,
  1e9: /(?<![\p{L}\p{N}])(?:billions?|milliards?)(?![\p{L}\p{N}])/iu,
  1e12: /(?<![\p{L}\p{N}])trillions?(?![\p{L}\p{N}])/iu,
};
// Any label before the first colon that mentions a percent ("(%)", "(% of GDP)", "(% du PIB)") marks a percent measure.
const isPercentLabel = (entryText: string) => /%|pour cent/i.test(entryText.split(/\s?:/)[0] ?? "");

/** Is answer number `a` the entry number `b`? Same signed digits and same decimal places (no added precision).
 *  Scale words must agree (fix1 C2): an answer scale s matches an entry number of scale s, or an unscaled entry number
 *  when `entryText` (given for cards only) carries that scale word ("GDP ($ millions): 9,719"); the answer may omit the
 *  entry's scale. An answer "%" needs the entry number to carry "%" itself or through a percent label (R2-M3, R3-U1).
 *  Unit conversion is deliberately NOT supported: "1.2 million" never matches "1,200,000" (spec §4 rule 2). */
export function sameNumber(a: Num, b: Num, entryText?: string): boolean {
  if (a.base !== b.base || a.dec !== b.dec) return false;
  if (a.pct && !b.pct && !(entryText !== undefined && isPercentLabel(entryText))) return false;
  if (a.scale === 1 || a.scale === b.scale) return true;
  return b.scale === 1 && entryText !== undefined && (SCALE_WORD[a.scale]?.test(entryText) ?? false);
}
