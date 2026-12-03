// Structured fragments that are literal tokens, not quotable figures (fix1 C1, fix2 R2-I1/I7). They are blanked (same
// length) out of the text before number extraction and recorded as normalised keys; an answer's keys must appear in a
// cited entry. Separators are written as u00a0 (NO-BREAK SPACE) and u202f (NARROW NO-BREAK SPACE) escapes inside
// strings so they stay visible in review.

export const SEP = "[\\u00a0\\u202f ]";
const NUMP = `\\d{1,3}(?:[,\\u00a0\\u202f ]\\d{3}(?!\\d))+(?:[.,]\\d+)?|\\d+(?:[.,]\\d+)?`;
const UNITS = "hab|habitants?|inhabitants|people|residents|workers|actives?|persons|pop|population|capita";

export const TABLE_ID = /(?<![\d-])\d{2}-\d{2}-\d{4}-\d{2}(?![\d-])/g;
const SECTION = /§\s?\d+(?:\.\d+)*/g;
const PERIOD = /(?<![\d-])(\d{4})(-(?:0[1-9]|1[0-2])(?:-(?:0[1-9]|[12]\d|3[01]))?)(?![\d-])/g;
const LEGEND = /\([^()]*(?:median|médiane)[^()]*\)/giu;
// Quarters, optionally "YTD" / "cumul (au)": Q3 and T3 are the same quarter; the year after them stays quotable.
const QUARTER = /(?<![\p{L}\p{N}])((?:YTD|ytd|cumul(?: au)?)\s+)?[QT]([1-4])(?![\p{L}\p{N}])/gu;
// "per 1,000", "pour 1 000 hab.", "per 100k", "/ 100k": a denominator only when the number is a power of ten or is
// followed by a unit word. "Pour 2025", "for 2026" are years.
const DEN = new RegExp(`((?<![\\p{L}])(?:per|pour|for)\\s+|/\\s+)(${NUMP})(\\s?[kM](?![\\p{L}\\p{N}]))?` +
  `(?=(\\s+(?:${UNITS})(?![\\p{L}\\p{N}]))?)`, "giu");

export const blank = (s: string) => " ".repeat(s.length);
/** Lower-case, one kind of space, collapsed. */
export const norm = (s: string) => s.toLowerCase().replace(new RegExp(SEP, "g"), " ").replace(/\s+/g, " ").trim();

function denValue(num: string, suffix: string | undefined): number {
  let s = num.replace(new RegExp(SEP, "g"), "");
  s = /^\d{1,3}(,\d{3})+(\.\d+)?$/.test(s) ? s.replace(/,/g, "") : s.replace(",", ".");
  const k = suffix?.trim().toLowerCase();
  return Number(s) * (k === "k" ? 1e3 : k === "m" ? 1e6 : 1);
}

export interface Masked { text: string; literals: Set<string>; }

export function mask(source: string): Masked {
  const literals = new Set<string>();
  let text = source;
  text = text.replace(LEGEND, (m) => { literals.add(`legend:${(m.match(/\d+/g) ?? []).join(",")}`); return blank(m); });
  text = text.replace(TABLE_ID, (m) => { literals.add(`tid:${m}`); return blank(m); });
  text = text.replace(SECTION, (m) => { literals.add(`sec:${m.replace(/[§\s]/g, "")}`); return blank(m); });
  text = text.replace(QUARTER, (m, pre: string | undefined, q: string) => { literals.add(`qtr:${q}${pre ? ":ytd" : ""}`); return blank(m); });
  text = text.replace(PERIOD, (_m, y: string, rest: string) => { literals.add(`per:${y}${rest}`); return y + blank(rest); });
  text = text.replace(DEN, (m, prep: string, num: string, suf: string | undefined, unit: string | undefined) => {
    const v = denValue(num, suf);
    if (!unit && !/^10+$/.test(String(v))) return m;
    literals.add(`den:${v}`);
    return prep + blank(num) + blank(suf ?? "");
  });
  return { text, literals };
}
