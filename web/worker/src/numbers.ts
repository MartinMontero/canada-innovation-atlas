import { mask, SEP } from "./tokens";
import type { Lang } from "./types";

export interface Num {
  value: number; base: number; scale: number; approx: boolean; raw: string; index: number;
  end: number;   // index just past the number and its scale word
  dec: number;   // decimal places as written
}

// FR group separators: regular space, NO-BREAK SPACE (U+00A0, what Intl fr-CA emits) and NARROW NO-BREAK SPACE (U+202F),
// written as escapes in strings (see tokens.ts SEP). A leading "-" or U+2212 is a sign when it starts the number.
const SIGN = "(?:(?<![\\p{L}\\p{N}.,])([-\\u2212]))?";
const NUM: Record<Lang, string> = {
  en: `${SIGN}(\\d{1,3}(?:,\\d{3})+|\\d+)(\\.\\d+)?`,
  fr: `${SIGN}(\\d{1,3}(?:${SEP}\\d{3})+|\\d+)(,\\d+)?`,
};
const SUFFIX = /^\s?(?:(k|M|B|G)\b|(thousand|millions?|billions?|milliards?)\b)/;
const SCALE: Record<string, number> = { k: 1e3, M: 1e6, B: 1e9, G: 1e9, thousand: 1e3, million: 1e6, millions: 1e6,
  billion: 1e9, billions: 1e9, milliard: 1e9, milliards: 1e9 };

/** Quotable numbers in text. Structured fragments (table ids, periods, section refs, denominators, legends) are
 *  masked first (tokens.ts). Entry text skips digits glued to a letter, "_" or ":" (ids); the answer side
 *  ({answer:true}) does not, so "CAD99,999" and "GDP:99,999" are checked. */
export function extractNumbers(source: string, lang: Lang, opts: { answer?: boolean } = {}): Num[] {
  const text = mask(source).text;
  const out: Num[] = [];
  const re = new RegExp(NUM[lang], "gu");
  for (let m = re.exec(text); m; m = re.exec(text)) {
    const prev = text[m.index - 1] ?? "";
    if (!opts.answer && /[\p{L}_:]/u.test(prev)) continue;
    const int = m[2]!.replace(new RegExp(SEP + "|,", "g"), "");
    const frac = (m[3] ?? "").replace(",", ".");
    const base = Number(int + frac) * (m[1] ? -1 : 1);
    const s = SUFFIX.exec(text.slice(m.index + m[0].length));
    const scale = s ? SCALE[s[1] ?? s[2] ?? ""] ?? 1 : 1;
    const approx = /≈\s*\$?\s*$/.test(text.slice(Math.max(0, m.index - 4), m.index));
    out.push({ value: base * scale, base, scale, approx, raw: m[0], index: m.index,
      end: m.index + m[0].length + (s ? s[0].length : 0), dec: frac ? frac.length - 1 : 0 });
  }
  return out;
}

const SCALE_WORD: Record<number, RegExp> = {
  1e3: /(?<![\p{L}\p{N}])(?:thousands?|milliers?|mille)(?![\p{L}\p{N}])/iu,
  1e6: /(?<![\p{L}\p{N}])millions?(?![\p{L}\p{N}])/iu,
  1e9: /(?<![\p{L}\p{N}])(?:billions?|milliards?)(?![\p{L}\p{N}])/iu,
};

/** Is answer number `a` the entry number `b`? Same signed digits and same decimal places (no added precision).
 *  Scale words must agree (fix1 C2): an answer scale s matches an entry number of scale s, or an unscaled entry number
 *  when the entry text carries that scale word ("GDP ($ millions): 9,719"); the answer may omit the entry's scale.
 *  Unit conversion is deliberately NOT supported: "1.2 million" never matches "1,200,000" (spec §4 rule 2). */
export function sameNumber(a: Num, b: Num, entryText?: string): boolean {
  if (a.base !== b.base || a.dec !== b.dec) return false;
  if (a.scale === 1 || a.scale === b.scale) return true;
  return b.scale === 1 && entryText !== undefined && (SCALE_WORD[a.scale]?.test(entryText) ?? false);
}
