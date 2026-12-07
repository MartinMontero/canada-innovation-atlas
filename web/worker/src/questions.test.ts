import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { validate } from "./validate";

type Q = { q: string; lang: string; region: string | null; expect: string };
const read = (p: string) => JSON.parse(readFileSync(new URL(p, import.meta.url), "utf-8"));
const qs = read("../eval/questions.json") as Q[];
const regions = read("../../public/data/regions.json") as { cma: { id: string; name: string }[] };

describe("eval questions", () => {
  it("has 20 English and 20 French questions", () => {
    expect(qs.filter((x) => x.lang === "en")).toHaveLength(20);
    expect(qs.filter((x) => x.lang === "fr")).toHaveLength(20);
  });
  it("sends a body the Worker validator accepts, exactly as run.ts builds it", () => {
    for (const x of qs) {
      const v = validate({ question: x.q, lang: x.lang, region: x.region, lens: null });
      expect(v, x.q).not.toBeNull();
      expect(v!.question).toBe(x.q);
    }
  });
  it("uses a known expectation", () => {
    for (const x of qs) {
      expect(["answer", "sources", "no_match"]).toContain(x.expect);
    }
  });
  it("points the region questions at real CMAs", () => {
    const name = (id: string) => regions.cma.find((c) => c.id === id)?.name;
    expect(name("001")).toBe("St. John's");
    expect(name("462")).toBe("Montréal");
    for (const x of qs.filter((y) => y.region)) expect(name(x.region!), x.q).toBeDefined();
  });
});
