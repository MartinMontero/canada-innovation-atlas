// Structured fragments that are literal tokens, not quotable figures (fix1 C1). They are blanked (same length) out of
// the text before number extraction and recorded as normalised keys; an answer's keys must appear in a cited entry.
// Separators are written as u00a0 (NO-BREAK SPACE) and u202f (NARROW NO-BREAK SPACE) escapes inside strings so they
// stay visible in review.

export const SEP = "[\\u00a0\\u202f ]";
const NUMP = `\\d{1,3}(?:[,\\u00a0\\u202f ]\\d{3})+(?:[.,]\\d+)?|\\d+(?:[.,]\\d+)?`;
const KM = `\\s?[kM](?![\\p{L}\\p{N}])`;
const UNIT = `(?=\\s+(?:pop|population|people|persons|residents|inhabitants|hab|habitants|capita)(?![\\p{L}\\p{N}]))`;

export const TABLE_ID = /(?<![\d-])\d{2}-\d{2}-\d{4}-\d{2}(?![\d-])/g;
const SECTION = /§\s?\d+(?:\.\d+)*/g;
const PERIOD = /(?<![\d-])(\d{4})(-(?:0[1-9]|1[0-2])(?:-(?:0[1-9]|[12]\d|3[01]))?)(?![\d-])/g;
const LEGEND = /\([^()]*(?:median|médiane)[^()]*\)/giu;
// "per 1,000", "pour 1 000 hab.", "per 100k" always; "for 1,000 pop." and "/ 100k" only with a k/M or unit word.
const DEN_A = new RegExp(`((?<![\\p{L}])(?:per|pour)\\s+)(${NUMP})(${KM})?`, "giu");
const DEN_B = new RegExp(`((?<![\\p{L}])for\\s+|/\\s+)(${NUMP})(?:(${KM})|${UNIT})`, "giu");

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
  text = text.replace(PERIOD, (_m, y: string, rest: string) => { literals.add(`per:${y}${rest}`); return y + blank(rest); });
  for (const re of [DEN_A, DEN_B])
    text = text.replace(re, (_m, prep: string, num: string, suf?: string) => {
      literals.add(`den:${denValue(num, suf)}`); return prep + blank(num) + blank(suf ?? "");
    });
  return { text, literals };
}
