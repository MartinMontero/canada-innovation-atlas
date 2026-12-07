import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { STAGES, colon, formatMetric, num, t } from "../../src/i18n";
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
    const estimated = cards.filter((x) => x.status === "estimated");
    expect(estimated.length).toBeGreaterThan(0);
    for (const c of estimated) expect(c.text).toContain("≈");
  });
  it("excludes metrics of hidden layers", () => {
    for (const c of cards.filter((x) => x.measure && x.measure !== "chain")) expect(metricShown(bundle.layers, c.measure!)).toBe(true);
  });
  it("has unique ids", () => {
    expect(new Set(cards.map((c) => c.id)).size).toBe(cards.length);
  });
  describe("chain cards", () => {
    const chain = cards.filter((x) => x.measure === "chain");
    it("exist for ERs and CMAs in both languages, never for census agglomerations", () => {
      for (const level of ["cma", "er"] as const) for (const lang of ["en", "fr"] as const)
        expect(chain.some((c) => c.level === level && c.lang === lang)).toBe(true);
      const ca = new Set(bundle.regions.cma.filter((c) => c.cmatype !== "B").map((c) => c.id));
      for (const c of chain.filter((x) => x.level === "cma")) expect(ca.has(c.region!)).toBe(false);
    });
    it("carry no breaks or leakage wording and only the digits Chain() renders", () => {
      for (const c of chain) {
        expect(c.text).not.toMatch(/drop|baisse|leak|fuite/i);
        const legend = t("stageScores", c.lang);
        const rest = c.text.replace(legend, "");
        const scores = rest.match(/\d[\d\s\u00a0\u202f,.]*/g) ?? [];
        // every digit run must be a stage score (0-100) or part of the place name
        for (const n of scores) if (!c.title.includes(n.trim())) expect(Number(n.replace(/\D/g, ""))).toBeLessThanOrEqual(100);
      }
    });
    it("does not state a science score while the science layer is hidden", () => {
      const hiddenBundle = { ...bundle, layers: { ...bundle.layers, science: { ...bundle.layers.science, display: false } } } as typeof bundle;
      for (const c of buildCards(hiddenBundle).filter((x) => x.measure === "chain")) {
        const sci = `${STAGES.science![c.lang]}${colon(c.lang)} ${t("pending", c.lang)}`;
        expect(c.text).toContain(sci);
      }
    });
    it("states the stage scores as the site formats them", () => {
      const sample = chain.find((c) => c.lang === "en" && c.level === "er")!;
      const s = bundle.scores.er.regions.find((r) => r.id === sample.region)!;
      for (const st of ["patents", "startups", "scaleup"] as const) {
        const sc = s.stages[st].score;
        expect(sample.text).toContain(`${STAGES[st]![ "en"]}: ${sc === null ? t("notAvailable", "en") : num(sc, "en")}`);
      }
    });
  });
});
