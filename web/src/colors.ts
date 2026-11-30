// Map colours. Biomes follow the NRCan 2020 land cover legend in spirit; the sequential ramp is
// a colourblind-safe yellow-green-blue (ColorBrewer YlGnBu, 5 classes).

export const BIOME_COLORS: Record<string, string> = {
  boreal_forest: "#3f6b46",
  temperate_forest: "#6a9a4a",
  prairie_cropland: "#d8c27e",
  tundra: "#b3b8a1",
  wetland: "#6aa49a",
  alpine_barren: "#c4beb4",
  urban: "#b5524a",
  water: "#7d9cc4",
};

export const RAMP = ["#ffffcc", "#a1dab4", "#41b6c4", "#2c7fb8", "#253494"];
export const NO_DATA = "#9aa0a6";
export const NO_DEALS = "#e8e2d6";
export const WONDER = "#7b3fa0";
export const BEACON = "#1f78b4";
export const COMPUTE = "#e66101";

// Blend a hex colour toward a background colour (for muted context hexes).
export function mute(hex: string, toward: string, amount: number): string {
  const p = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const a = p(hex);
  const b = p(toward);
  const c = a.map((v, i) => Math.round(v + ((b[i] ?? v) - v) * amount));
  return `#${c.map((v) => v.toString(16).padStart(2, "0")).join("")}`;
}

// Quantile classes: returns breaks (upper bounds of the first 4 classes) and a classifier.
export function quantiles(values: number[], n = RAMP.length): { breaks: number[]; classOf: (v: number) => number } {
  const xs = [...values].sort((a, b) => a - b);
  const breaks: number[] = [];
  for (let i = 1; i < n; i++) {
    const idx = Math.min(xs.length - 1, Math.floor((i * xs.length) / n));
    breaks.push(xs[idx] ?? 0);
  }
  const classOf = (v: number) => {
    let c = 0;
    while (c < breaks.length && v >= (breaks[c] ?? Infinity)) c++;
    return c;
  };
  return { breaks, classOf };
}
