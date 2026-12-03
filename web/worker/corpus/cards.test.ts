import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { formatMetric } from "../../src/i18n";
import { metricShown } from "../../src/shown";
import type { Layers, Regions, Scores } from "../../src/types";
import { buildCards } from "./cards";

const read = <T>(n: string): T => JSON.parse(readFileSync(new URL(`../../public/data/${n}`, import.meta.url), "utf-8")) as T;
const bundle = { regions: read<Regions>("regions.json"), scores: read<Scores>("scores.json"), layers: read<Layers>("layers.json") };
const cards = buildCards(bundle);

describe("fact cards", () => {
  it("covers every region level in both languages", () => {
    for (const level of ["cma", "er", "pr"] as const) for (const lang of ["en", "fr"] as const)
      expect(cards.some((c) => c.level === level && c.lang === lang)).toBe(true);
  });
  it("shows each value exactly as the site formats it", () => {
    for (const c of cards.filter((x) => x.measure && x.measure !== "chain")) {
      const list = bundle.regions[c.level!] as { id: string; metrics: Record<string, unknown> }[];
      const m = list.find((r) => r.id === c.region)!.metrics[c.measure!] as Parameters<typeof formatMetric>[1];
      expect(c.text).toContain(formatMetric(c.measure!, m, c.lang));
    }
  });
  it("never shows a number for N/A or blocked values", () => {
    for (const c of cards.filter((x) => x.status === "na" || x.status === "blocked")) expect(c.value).toBeNull();
  });
  it("keeps ≈ on estimates", () => {
    for (const c of cards.filter((x) => x.status === "estimated")) expect(c.text).toContain("≈");
  });
  it("excludes metrics of hidden layers", () => {
    for (const c of cards.filter((x) => x.measure && x.measure !== "chain")) expect(metricShown(bundle.layers, c.measure!)).toBe(true);
  });
  it("has unique ids", () => {
    expect(new Set(cards.map((c) => c.id)).size).toBe(cards.length);
  });
});
