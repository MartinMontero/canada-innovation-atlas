/// <reference types="node" />
import { readFileSync } from "node:fs";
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
    expect(CMA_SECTIONS.patentsFunding).toEqual(["patents_per_100k", "ip_retention_pct", "pct_patents_per_100k", "epo_patents_per_100k", "federal_reach",
      "tech_funding_per_capita"]);
    expect(ER_SECTIONS.economy).toEqual(["population"]);
    expect(PR_SECTIONS.capital).toEqual(["vc_musd", "vc_deals", "vc_per_capita"]);
  });
  it("a hidden layer hides its metrics", () => {
    const layers = { patents_ip: { display: false, conditions: ["F10"] } } as unknown as Layers;
    expect(metricShown(layers, "patents_per_100k")).toBe(false);
    expect(metricShown(layers, "population")).toBe(true);
  });
  it("every METRIC_LAYER value is a layer in the published layers.json", () => {
    const layers = JSON.parse(readFileSync(new URL("../public/data/layers.json", import.meta.url), "utf8")) as Layers;
    for (const [k, layer] of Object.entries(METRIC_LAYER)) expect(layers[layer], `${k} -> ${layer}`).toBeDefined();
  });
  it("every lens measure is a shown metric or has a layer gate", () => {
    const shown = new Set([...shownKeys("cma"), ...shownKeys("er"), ...shownKeys("pr")]);
    for (const [lens, keys] of Object.entries(LENS_MEASURES))
      for (const k of keys.filter((x) => x !== "chain")) expect(k in METRIC_LAYER || shown.has(k), `${lens}: ${k}`).toBe(true);
  });
});
