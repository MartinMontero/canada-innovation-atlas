import { describe, expect, it } from "vitest";
import { langIndex, summarize } from "./sources";

const corpus = [
  { id: "card:cma:462:gdp_per_capita:fr", lang: "fr" },
  { id: "card:cma:462:gdp_per_capita:en", lang: "en" },
  { id: "policy:sif:fr-foire-aux-questions:0", lang: "fr" },
].map((e) => JSON.stringify(e)).join("\n") + "\n";

describe("eval source summary", () => {
  it("reads each id's language from the corpus", () => {
    const langs = langIndex(corpus);
    expect(langs.get("policy:sif:fr-foire-aux-questions:0")).toBe("fr");
    expect(langs.size).toBe(3);
  });

  it("counts sources in the question's language and marks the cited ones", () => {
    const langs = langIndex(corpus);
    const s = summarize(
      [{ id: "card:cma:462:gdp_per_capita:fr" }, { id: "card:cma:462:gdp_per_capita:en" }, { id: "unknown:id" }],
      [{ id: "card:cma:462:gdp_per_capita:fr" }], "fr", langs);
    expect(s.total).toBe(3);
    expect(s.same_lang).toBe(1);
    expect(s.ids).toEqual([
      { id: "card:cma:462:gdp_per_capita:fr", lang: "fr", cited: true },
      { id: "card:cma:462:gdp_per_capita:en", lang: "en", cited: false },
      { id: "unknown:id", lang: null, cited: false },
    ]);
  });

  it("handles a reply with no sources", () => {
    expect(summarize(undefined, undefined, "en", new Map())).toEqual({ ids: [], same_lang: 0, total: 0 });
  });
});
