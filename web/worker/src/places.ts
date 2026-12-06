// Misattribution (final review C2): a correct figure given to the wrong place or the wrong measure. Names come from the
// generated gazetteer (every card's region, province and measure name, EN and FR; see worker/corpus/gazetteer.ts) plus
// the cited cards' own names. Deterministic, no I/O.
//
// Not covered (recorded in the final-fix report): a place named only after its figure ("5.5 in St. John's and 3.0 in
// Grand Falls-Windsor" reads the second figure against St. John's and fails safe); a measure swap between two co-cited
// cards of different measures in one sentence; region names the cards never use (nicknames, "the capital"); the
// single-word compass ERs below.
import gazetteer from "./gazetteer.json";
import { B0, B1 } from "./claims";
import { cardPlace, esc, valueSegment } from "./entry";
import type { Entry } from "./types";

// Economic regions named by a compass word only: too common as plain words to read as a place.
const NOT_DETECTED = new Set(["north", "northern", "southern", "northeast", "northwest", "southeast", "southwest",
  "north central", "south central"]);
const DASH = "[-–—‑]";

/** Accents off, one UTF-16 unit for one, so indexes into the folded text are indexes into the original. */
export const fold = (s: string): string => s.split("").map((c) => c.normalize("NFD")[0] ?? c).join("");
/** Comparable form of a name: folded, lower case, one kind of dash, apostrophe and space. */
const key = (s: string) => fold(s).toLowerCase().replace(new RegExp(`\\s*${DASH}\\s*`, "g"), "-").replace(/’/g, "'")
  .replace(/\s+/g, " ").trim();
/** Regex source for a name: any dash with or without spaces, either apostrophe, optional full stop in "St." forms. */
const pattern = (name: string) => fold(name).trim().split(new RegExp(`\\s*${DASH}\\s*`)).map((part) =>
  part.split(/\s+/).map((w) => esc(w).replace(/['’]/g, "['’]").replace(/\\\./g, "\\.?")).join("\\s+")).join(`\\s*${DASH}\\s*`);

interface Mention { k: string; text: string; index: number; end: number }
interface Place { own: Set<string>; parent: string }

/** A cited card's own names (its place, and each part of a spaced-dash place such as "Ottawa - Gatineau") and province. */
function placeOf(e: Entry): Place {
  const { place, parent } = cardPlace(e);
  const own = new Set([place, ...place.split(new RegExp(`\\s+${DASH}\\s+`))].filter((x) => x.trim().length > 1).map(key));
  return { own, parent: parent ? key(parent) : "" };
}

const regexOf = (names: string[]) => {
  const uniq = [...new Map(names.filter((n) => n.trim().length > 1).map((n) => [key(n), n])).values()]
    .sort((a, b) => b.length - a.length);
  return uniq.length ? new RegExp(`${B0}(?:${uniq.map(pattern).join("|")})${B1}`, "gu") : null;
};
const GAZ_PLACES = regexOf(gazetteer.places.filter((p) => !NOT_DETECTED.has(key(p))));
const MEASURES = gazetteer.measures.map((g) => g.map((c) => new RegExp(`${B0}${pattern(c)}${B1}`, "iu")));

/** Place names in the sentence: gazetteer names and the cited cards' own names, longest first where they overlap
 *  ("Grand Falls-Windsor" is one place, not "Windsor"). */
function mentions(sentence: string, cited: string[]): Mention[] {
  const folded = fold(sentence);
  const all = [GAZ_PLACES, regexOf(cited)].flatMap((re) => (re ? [...folded.matchAll(re)] : []))
    .map((m) => ({ k: key(m[0]), text: sentence.slice(m.index, m.index + m[0].length), index: m.index, end: m.index + m[0].length }))
    .sort((a, b) => a.index - b.index || b.end - a.end);
  const out: Mention[] = [];
  for (const m of all) if (!out.length || m.index >= out[out.length - 1]!.end) out.push(m);
  return out;
}

/** One claim sentence: `figures` are its non-year numbers that resolve to cards, each with the cards that hold it.
 *  Returns failure details (rule 2). */
export function misattributed(sentence: string, entries: Entry[], figures: { raw: string; index: number; cards: Entry[] }[]): string[] {
  if (!figures.length) return [];
  const cards = entries.filter((e) => e.kind === "card");
  const places = cards.map(placeOf);
  const cited = new Set(places.flatMap((p) => [...p.own, p.parent]).filter(Boolean));
  const found = mentions(sentence, cards.flatMap((e) => { const p = cardPlace(e); return [p.place, p.parent]; }));
  const out: string[] = [];
  // A region the sentence names must be one of the cited places (or their provinces).
  for (const m of found) if (!cited.has(m.k)) out.push(`names a region it does not cite: ${m.text}`);
  // The nearest place before a figure must be the place of a card that holds the figure; its province is accepted
  // only when the card's own place is also named.
  for (const n of figures) {
    const before = found.filter((m) => m.end <= n.index).pop();
    if (!before) continue;
    const fits = n.cards.some((c) => {
      const p = placeOf(c);
      return p.own.has(before.k) || (before.k === p.parent && found.some((m) => p.own.has(m.k)));
    });
    if (!fits) out.push(`figure ${n.raw} given to ${before.text}`);
  }
  // A measure name (EN or FR) must belong to a cited card's measure.
  const values = cards.map((e) => fold(valueSegment(e)));
  const folded = fold(sentence);
  gazetteer.measures.forEach((names, i) => {
    const res = MEASURES[i]!;
    const hit = res.findIndex((re) => re.test(folded));
    if (hit >= 0 && !values.some((v) => res.some((re) => re.test(v)))) out.push(`names a measure it does not cite: ${names[hit]}`);
  });
  return out;
}
