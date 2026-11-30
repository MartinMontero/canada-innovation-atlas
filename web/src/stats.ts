import type { Bundle } from "./types";

// Every number that appears in explanatory prose is derived here from the bundle,
// so the text can never drift from the data (CLAUDE.md rule 1).
export interface Stats {
  hexKm2: number;
  spacingKm: number;
  nCma: number;
  nEr: number;
  gdpYear: string;
  olderBoundaryCma: number;
  flaggedCma: number;
  vcPeriod: string;
}

export function computeStats(b: Bundle): Stats {
  const cmas = b.regions.cma.filter((c) => c.cmatype === "B");
  const gdpYears = new Set(cmas.map((c) => c.metrics.gdp_musd?.year).filter((y): y is string => !!y));
  const older = cmas.filter((c) => /20(11|16)-vintage/.test(c.metrics.gdp_musd?.note ?? "")).length;
  const vc = b.regions.pr.map((p) => p.metrics.vc_musd?.year).find((y) => !!y) ?? "";
  return {
    hexKm2: Math.round(b.grid.meta.hex_area_km2),
    spacingKm: b.grid.meta.spacing_m / 1000,
    nCma: cmas.length,
    nEr: b.regions.er.length,
    gdpYear: [...gdpYears].join(", "),
    olderBoundaryCma: older,
    flaggedCma: cmas.filter((c) => c.metrics.gdp_boundary_flag?.value === true).length,
    vcPeriod: vc,
  };
}
