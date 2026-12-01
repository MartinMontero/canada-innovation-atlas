import type { Bundle, Grid, Preservation } from "./types";

// Relative URLs so the static build works from any path (vite base "./").
const BASE = "data/";

async function getJson<T>(name: string): Promise<T> {
  const res = await fetch(BASE + name);
  if (!res.ok) throw new Error(`${name}: HTTP ${res.status}`);
  return (await res.json()) as T;
}

export async function loadBundle(): Promise<Bundle> {
  const [grid, regions, scores, features, layers, findings, provenance, science] = await Promise.all([
    getJson<Bundle["grid"]>("hex20.json"),
    getJson<Bundle["regions"]>("regions.json"),
    getJson<Bundle["scores"]>("scores.json"),
    getJson<Bundle["features"]>("map_features.json"),
    getJson<Bundle["layers"]>("layers.json"),
    getJson<Bundle["findings"]>("findings.json"),
    getJson<Bundle["provenance"]>("provenance.json"),
    getJson<Bundle["science"]>("science_context.json"),
  ]);
  return { grid, regions, scores, features, layers, findings, provenance, science };
}

const insetCache = new Map<string, Promise<Grid>>();

// 10 km corridor insets load on demand (not part of the initial payload).
export function loadInset(id: string): Promise<Grid> {
  let p = insetCache.get(id);
  if (!p) {
    p = getJson<Grid>(`hex10_${id}.json`);
    insetCache.set(id, p);
  }
  return p;
}

let preservation: Promise<Preservation> | null = null;

// The preservation record is reference material: fetched only when a reader opens it.
export function loadPreservation(): Promise<Preservation> {
  preservation ??= getJson<Preservation>("preservation.json").catch((err) => { preservation = null; throw err; });
  return preservation;
}
