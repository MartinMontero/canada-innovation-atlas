import { describe, expect, it } from "vitest";
import { ASK_MAX, ASK_OFF, answerParts, ask, askBody, followAction, normalizeResult, sourceByN } from "./ask";
import type { AskSource } from "./ask";

const json = (status: number, body: unknown) => async () => new Response(JSON.stringify(body), { status });
const src = { n: 1, id: "a", label: "Atlas data", title: "T", url: "https://x.test", vintage: "2021", region: "001", level: "cma" };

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
    expect(followAction({ ...src, region: "001", level: null } as AskSource)).toEqual({ kind: "open", url: "https://x.test" });
    expect(followAction({ ...src, region: null, level: "cma" } as AskSource)).toEqual({ kind: "open", url: "https://x.test" });
  });
});

describe("source urls", () => {
  it("drops sources whose url is not http(s)", () => {
    const bad = ["javascript:alert(1)", "data:text/html,x", "ftp://x.test", "not a url", ""];
    for (const url of bad) expect(normalizeResult({ mode: "sources", reason: "busy", sources: [{ ...src, url }] })?.sources).toEqual([]);
    expect(normalizeResult({ mode: "sources", reason: "busy", sources: [{ ...src, url: "http://x.test/a" }] })?.sources).toHaveLength(1);
  });
});
