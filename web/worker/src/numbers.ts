import type { Lang } from "./types";

export interface Num { value: number; base: number; scale: number; approx: boolean; raw: string; index: number; }

// FR group separators: regular space, NO-BREAK SPACE (U+00A0, what Intl fr-CA emits) and NARROW NO-BREAK SPACE (U+202F).
const NUM: Record<Lang, RegExp> = {
  en: /(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?/g,
  fr: /(\d{1,3}(?:[   ]\d{3})+|\d+)(,\d+)?/g,
};
const SUFFIX = /^\s?(?:(k|M|B|G)\b|(thousand|millions?|billions?|milliards?)\b)/;
const SCALE: Record<string, number> = { k: 1e3, M: 1e6, B: 1e9, G: 1e9, thousand: 1e3, million: 1e6, millions: 1e6,
  billion: 1e9, billions: 1e9, milliard: 1e9, milliards: 1e9 };

/** StatCan-style table ids ("33-10-1176-01") are identifiers, not figures: their fragments must neither
 *  satisfy nor be checked as numbers ("33" is not a value because it starts a table id). */
export const TABLE_ID = /(?<![\d-])\d{2}-\d{2}-\d{4}-\d{2}(?![\d-])/g;

export function extractNumbers(source: string, lang: Lang): Num[] {
  const text = source.replace(TABLE_ID, (m) => " ".repeat(m.length));   // same length keeps indexes
  const out: Num[] = [];
  const re = new RegExp(NUM[lang].source, "g");
  for (let m = re.exec(text); m; m = re.exec(text)) {
    const prev = text[m.index - 1] ?? "";
    if (/[\p{L}_:]/u.test(prev)) continue;               // part of a word or id (e.g. "card:cma:001")
    const int = m[1]!.replace(/[,   ]/g, "");
    const frac = (m[2] ?? "").replace(",", ".");
    const base = Number(int + frac);
    const s = SUFFIX.exec(text.slice(m.index + m[0].length));
    const scale = s ? SCALE[s[1] ?? s[2] ?? ""] ?? 1 : 1;
    const approx = /≈\s*\$?\s*$/.test(text.slice(Math.max(0, m.index - 4), m.index));
    out.push({ value: base * scale, base, scale, approx, raw: m[0], index: m.index });
  }
  return out;
}

/** Same digits (in any EN/FR formatting), with or without the entry's scale word. "$1,200 million" does not
 *  match "$1.2 billion": converting units is computing a new number (spec §4 rule 2). */
export function sameNumber(a: Num, b: Num): boolean {
  return a.base === b.base && (a.scale === b.scale || a.scale === 1 || b.scale === 1);
}
