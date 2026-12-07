import { existsSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import bundled from "../src/gazetteer.json";
import { buildGazetteer } from "./gazetteer";

const card = (title: string, measure: string) => ({ kind: "card", title, measure });

describe("gazetteer (final review C2)", () => {
  it("reads place, province and measure name from card titles", () => {
    const g = buildGazetteer([
      card("St. John's (Census metropolitan area, Newfoundland and Labrador) — Patents per 100k", "patents_per_100k"),
      card("St. John's (Région métropolitaine de recensement, Terre-Neuve-et-Labrador) — Brevets pour 100 000 hab.", "patents_per_100k"),
      card("Newfoundland and Labrador — Venture capital ($ millions)", "vc_musd"),
      card("Halifax (Census metropolitan area, Nova Scotia) — Population", "population"),
      { kind: "method", title: "Field guide › Toronto", measure: null },
    ]);
    expect(g.places).toEqual(["Halifax", "Newfoundland and Labrador", "Nova Scotia", "St. John's", "Terre-Neuve-et-Labrador"]);
    expect(g.measures).toEqual([["Brevets", "Patents"], ["Venture capital"]]);
  });
  const path = new URL("../../../data/processed/chat/corpus.jsonl", import.meta.url);
  it.skipIf(!existsSync(path))("the bundled gazetteer matches the corpus and stays small", () => {
    const rows = readFileSync(path, "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l) as { kind: string; title: string; measure: string | null });
    expect(bundled).toEqual(buildGazetteer(rows));
    expect(JSON.stringify(bundled).length).toBeLessThan(16_000);
    expect(bundled.places).toContain("Grand Falls-Windsor");
    expect(bundled.places).toContain("Montréal");
  });
});
