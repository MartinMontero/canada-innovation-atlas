import { describe, expect, it } from "vitest";
import { ASK_MAX, ASK_OFF, answerParts, ask, askBody, followAction, normalizeResult, sourceByN } from "./ask";
import type { AskSource } from "./ask";

const json = (status: number, body: unknown) => async () => new Response(JSON.stringify(body), { status });
const src = { n: 1, id: "a", label: "Atlas data", title: "T", url: "https://x.test/", vintage: "2021", region: "001", level: "cma" };

describe("ask helpers", () => {
  it("splits citation markers", () => {
    expect(answerParts("A [1] and B [2].")).toEqual([
      { kind: "text", text: "A " }, { kind: "cite", n: 1 }, { kind: "text", text: " and B " }, { kind: "cite", n: 2 }, { kind: "text", text: "." },
    ]);
  });
  it("handles empty text, no markers and adjacent markers", () => {
    expect(answerParts("")).toEqual([]);
    expect(answerParts("plain")).toEqual([{ kind: "text", text: "plain" }]);
    expect(answerParts("[1][2]")).toEqual([{ kind: "cite", n: 1 }, { kind: "cite", n: 2 }]);
    expect(answerParts("[x] [ 1 ]")).toEqual([{ kind: "text", text: "[x] [ 1 ]" }]);
  });
  it("sends the selected region and lens", () => {
    expect(askBody(" Why? ", "fr", { level: "cma", id: "001" }, "science")).toEqual({ question: "Why?", lang: "fr", region: "001", lens: "science" });
    expect(askBody("Why?", "en", null, "terrain")).toEqual({ question: "Why?", lang: "en", region: null, lens: "terrain" });
  });
  it("caps the question at the Worker limit", () => {
    expect(ASK_MAX).toBe(500);
    expect(askBody("x".repeat(600), "en", null, "terrain").question).toHaveLength(500);
  });
});

describe("normalizeResult", () => {
  it("accepts an answer and a sources result", () => {
    expect(normalizeResult({ mode: "answer", text: "Hi [1]", citations: [src], sources: [src] })?.mode).toBe("answer");
    expect(normalizeResult({ mode: "sources", reason: "busy", sources: [] })).toEqual({ mode: "sources", reason: "busy", sources: [] });
  });
  it("rejects unknown shapes and reasons", () => {
    expect(normalizeResult(null)).toBeNull();
    expect(normalizeResult("x")).toBeNull();
    expect(normalizeResult({ mode: "answer" })).toBeNull();
    expect(normalizeResult({ mode: "answer", text: 5, sources: [] })).toBeNull();
    expect(normalizeResult({ mode: "sources", reason: "weird", sources: [] })).toBeNull();
    expect(normalizeResult({ mode: "sources", reason: "busy" })).toBeNull();
  });
  it("drops malformed sources", () => {
    const r = normalizeResult({ mode: "sources", reason: "no_match", sources: [src, { n: "1" }, null] });
    expect(r && r.sources).toEqual([src]);
  });
});

describe("ask()", () => {
  const body = askBody("Q", "en", null, "terrain");
  it("returns a parsed answer", async () => {
    const r = await ask(body, json(200, { mode: "answer", text: "T [1]", citations: [src], sources: [src] }));
    expect(r.mode).toBe("answer");
  });
  it("throws ASK_OFF on 404", async () => {
    await expect(ask(body, json(404, {}))).rejects.toThrow(ASK_OFF);
  });
  it("maps 429 to rate_limited even without a usable body", async () => {
    expect(await ask(body, async () => new Response("slow down", { status: 429 }))).toEqual({ mode: "sources", reason: "rate_limited", sources: [] });
  });
  it("keeps a valid 200 sources/error body", async () => {
    expect(await ask(body, json(200, { mode: "sources", reason: "error", sources: [] }))).toEqual({ mode: "sources", reason: "error", sources: [] });
  });
  it("maps 400, 500, non-JSON and thrown fetches to a friendly error", async () => {
    const err = { mode: "sources", reason: "error", sources: [] };
    expect(await ask(body, json(400, { mode: "sources", reason: "error", sources: [] }))).toEqual(err);
    expect(await ask(body, json(500, { error: "boom" }))).toEqual(err);
    expect(await ask(body, async () => new Response("<html>oops</html>", { status: 200 }))).toEqual(err);
    expect(await ask(body, async () => { throw new TypeError("network"); })).toEqual(err);
  });
});

describe("sourceByN", () => {
  const a = { ...src, n: 1 } as AskSource;
  const b = { ...src, n: 2, id: "b" } as AskSource;
  it("finds a source by number, first match wins across lists", () => {
    expect(sourceByN([[a], [b, { ...a, id: "dup" } as AskSource]], 2)).toBe(b);
    expect(sourceByN([[a], [{ ...a, id: "dup" } as AskSource]], 1)).toBe(a);
  });
  it("returns undefined for an unknown n", () => {
    expect(sourceByN([[a]], 9)).toBeUndefined();
    expect(sourceByN([], 1)).toBeUndefined();
  });
});

describe("followAction", () => {
  it("selects the map when region and level are both set", () => {
    expect(followAction({ ...src, region: "001", level: "cma" } as AskSource)).toEqual({ kind: "map", selection: { level: "cma", id: "001" } });
  });
  it("opens the url when the region or the level is missing", () => {
    expect(followAction({ ...src, region: "001", level: null } as AskSource)).toEqual({ kind: "open", url: "https://x.test/" });
    expect(followAction({ ...src, region: null, level: "cma" } as AskSource)).toEqual({ kind: "open", url: "https://x.test/" });
  });
});

describe("source urls", () => {
  // Changed by final review C1: relative urls (the corpus's own "data/regions.json", "./") resolve against the page, and
  // an empty url is a source without a link; other schemes and protocol-relative urls are still dropped.
  it("drops sources whose url is not http(s)", () => {
    const bad = ["javascript:alert(1)", "data:text/html,x", "ftp://x.test", "//evil.test/x", "\\\\evil.test/x", "/\\evil.test/x", " javascript:alert(1)"];
    for (const url of bad) expect(normalizeResult({ mode: "sources", reason: "busy", sources: [{ ...src, url }] })?.sources, url).toEqual([]);
    expect(normalizeResult({ mode: "sources", reason: "busy", sources: [{ ...src, url: "http://x.test/a" }] })?.sources).toHaveLength(1);
  });
  it("resolves relative urls and stores the resolved href", () => {
    const r = normalizeResult({ mode: "sources", reason: "busy", sources: [{ ...src, url: "data/regions.json" }] });
    expect(r?.sources[0]?.url).toBe("http://localhost/data/regions.json");
  });
  it("keeps an empty url as a source without a link, which nothing opens", () => {
    const r = normalizeResult({ mode: "sources", reason: "busy", sources: [{ ...src, url: "", region: null, level: null }] });
    expect(r?.sources).toHaveLength(1);
    expect(followAction(r!.sources[0]!)).toEqual({ kind: "none" });
  });
});

describe("panel-Worker contract (final review C1)", () => {
  // Shaped from real corpus rows as the Worker's toSource() sends them.
  const card = { n: 1, id: "card:cma:001:patents_per_100k:en", label: "Atlas data",
    title: "St. John's (Census metropolitan area, Newfoundland and Labrador) — Patents per 100k", url: "data/regions.json",
    vintage: "2017-2021", region: "001", level: "cma" };
  const chain = { ...card, n: 2, id: "card:cma:001:chain:en", url: "data/scores.json", vintage: "" };
  const guide = { n: 3, id: "method:guide:chain:0:en", label: "Atlas method", title: "Field guide › The chain", url: "./",
    vintage: "", region: null, level: null };
  const doc = { ...guide, n: 4, id: "method:docs/STAGES.md:display:0:en", title: "docs/STAGES.md › Display",
    url: "https://github.com/MartinMontero/canada-innovation-atlas/blob/main/docs/STAGES.md#display" };
  const docUnlinked = { ...guide, n: 5, id: "method:docs/GRANTS.md:intro:0:en", title: "docs/GRANTS.md", url: "" };
  const policy = { n: 6, id: "policy:budget2026:en-chap1-en:1", label: "Policy document", title: "Chapter 1", url:
    "https://budget.canada.ca/2026/report-rapport/chap1-en.html", vintage: "2026-11-05", region: null, level: null };
  const all = [card, chain, guide, doc, docUnlinked, policy];
  it("keeps every source of an answer", () => {
    const r = normalizeResult({ mode: "answer", text: "St. John's has 5.5 patents per 100k [1].", citations: [card], sources: all });
    expect(r?.mode).toBe("answer");
    expect(r?.sources.map((s) => s.id)).toEqual(all.map((s) => s.id));
    expect(r?.mode === "answer" && r.citations.map((s) => s.id)).toEqual([card.id]);
    for (const s of r!.sources) expect(s.url === "" || /^https?:\/\//.test(s.url), s.id).toBe(true);
  });
  it("sends a card with region and level to the map", () => {
    const r = normalizeResult({ mode: "sources", reason: "unchecked", sources: all });
    expect(followAction(r!.sources[0]!)).toEqual({ kind: "map", selection: { level: "cma", id: "001" } });
    expect(followAction(r!.sources[2]!)).toEqual({ kind: "open", url: "http://localhost/" });
  });
});
