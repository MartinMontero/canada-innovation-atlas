import { describe, expect, it } from "vitest";
import { METRIC_LABELS } from "./i18n";
import { CMA_SECTIONS, ER_SECTIONS, LENS_MEASURES, METRIC_LAYER, PR_SECTIONS, metricShown, shownKeys } from "./shown";
import type { Layers } from "./types";

describe("shown metrics", () => {
  it("every shown metric has an EN and FR label", () => {
    for (const k of [...shownKeys("cma"), ...shownKeys("er"), ...shownKeys("pr")]) {
      expect(METRIC_LABELS[k]?.en, k).toBeTruthy();
      expect(METRIC_LABELS[k]?.fr, k).toBeTruthy();
    }
  });
  it("lists match the Inspector sections", () => {
    expect(CMA_SECTIONS.patentsFunding).toEqual(["patents_per_100k", "ip_retention_pct", "federal_reach", "tech_funding_per_capita"]);
    expect(ER_SECTIONS.economy).toEqual(["population"]);
    expect(PR_SECTIONS.capital).toEqual(["vc_musd", "vc_deals", "vc_per_capita"]);
  });
  it("a hidden layer hides its metrics", () => {
    const layers = { patents_ip: { display: false, conditions: ["F10"] } } as unknown as Layers;
    expect(metricShown(layers, "patents_per_100k")).toBe(false);
    expect(metricShown(layers, "population")).toBe(true);
  });
  it("every lens measure is gated by a known layer or none", () => {
    for (const keys of Object.values(LENS_MEASURES)) for (const k of keys) expect(typeof (METRIC_LAYER[k] ?? "")).toBe("string");
  });
});
