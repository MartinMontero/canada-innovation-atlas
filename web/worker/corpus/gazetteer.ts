// The checker's gazetteer (final review C2): every region name and every measure name the fact cards use, EN and FR,
// read from the card titles ("<Place> (<type>, <province>) — <measure label>"). Written by build.ts next to the checker
// as web/worker/src/gazetteer.json. Names only: no figures. No I/O.

import { measureCore, titlePlace } from "../src/names";

/** `measures` holds one group per measure: its EN and FR names, so an FR answer may name an EN card's measure. */
export interface Gazetteer { places: string[]; measures: string[][] }

// "Population" is left out: answers use it as a denominator word for every per-person measure.
const SKIP_MEASURE = new Set(["population"]);
const sort = (xs: Iterable<string>) => [...xs].sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));

export function buildGazetteer(entries: { kind: string; title: string; measure: string | null }[]): Gazetteer {
  const places = new Set<string>();
  const measures = new Map<string, Set<string>>();
  for (const e of entries) {
    if (e.kind !== "card") continue;
    const { place, parent } = titlePlace(e.title);
    if (place) places.add(place);
    if (parent) places.add(parent);
    const core = measureCore(e.title.split(" — ")[1] ?? "");
    if (!core || SKIP_MEASURE.has(core.toLowerCase())) continue;
    const k = e.measure ?? core;
    measures.set(k, (measures.get(k) ?? new Set()).add(core));
  }
  const groups = [...new Map([...measures.values()].map(sort).map((g) => [g.join("|"), g])).values()];
  return { places: sort(places), measures: groups.sort((a, b) => (a.join() < b.join() ? -1 : 1)) };
}
