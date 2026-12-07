import { describe, expect, it } from "vitest";
import { handleAsk, type Deps } from "./ask";
import { buildMessages, extractText } from "./generate";
import worker from "./index";
import { MAX_OUTPUT_TOKENS, MODELS, estimateEmbedNeurons, estimateGenNeurons, estimateNeurons } from "./models";
import { ftsQuery, rrf } from "./retrieve";
import type { Entry, Env } from "./types";
import { validate } from "./validate";

// Synthetic entries about a fictional place; not atlas data.
const card: Entry = { id: "card:cma:999:gdp_per_capita:en", vid: "v1", kind: "card", lang: "en",
  title: "Testville — GDP per person ($)", text: "Testville. GDP per person ($): 64,853 (2022).", url: "data/regions.json",
  vintage: "2022", region: "999", level: "cma", measure: "gdp_per_capita", status: "ok" };

function deps(over: Partial<Deps> = {}): Deps {
  let spend = 0;
  return {
    limit: async () => true, regionExists: async () => true, embed: async () => [0.1, 0.2],
    vectorSearch: async () => [{ vid: "v1", score: 0.8 }], textSearch: async () => ["v1"],
    entriesByVid: async () => [card], regionCards: async () => [],
    generate: async () => "Testville's GDP per person was $64,853 in 2022 [card:cma:999:gdp_per_capita:en].",
    spent: async () => spend, addSpend: async (n) => { spend += n; },
    model: MODELS["@cf/google/gemma-4-26b-a4b-it"]!, minScore: 0.45, ...over,
  };
}
const body = { question: "What is GDP per person in Testville?", lang: "en", region: null, lens: null };

describe("handleAsk", () => {
  it("returns a checked answer with numbered citations", async () => {
    const r = await handleAsk(body, "k", deps());
    expect(r.status).toBe(200);
    expect(r.body.mode).toBe("answer");
    if (r.body.mode === "answer") {
      expect(r.body.text).toBe("Testville's GDP per person was $64,853 in 2022 [1].");
      expect(r.body.citations[0]).toMatchObject({ n: 1, id: card.id, label: "Atlas data", region: "999", level: "cma" });
    }
  });
  it("adds no debug key unless the flag is set", async () => {
    for (const flag of [undefined, false]) {
      const r = await handleAsk(body, "k", deps(), flag);
      expect(r.body.mode).toBe("answer");
      expect("debug" in r.body).toBe(false);
    }
    const low = await handleAsk(body, "k", deps({ vectorSearch: async () => [{ vid: "v1", score: 0.1 }] }), false);
    expect("debug" in low.body).toBe(false);
  });
  it("returns debug.best when the flag is set, on every response made after retrieval", async () => {
    const ok = await handleAsk(body, "k", deps(), true);
    expect(ok.body).toMatchObject({ mode: "answer", debug: { best: 0.8 } });
    const low = await handleAsk(body, "k", deps({ vectorSearch: async () => [{ vid: "v1", score: 0.1 }] }), true);
    expect(low.body).toMatchObject({ mode: "sources", reason: "no_match", debug: { best: 0.1 } });
    const unchecked = await handleAsk(body, "k", deps({ generate: async () => "It was $1 [card:cma:999:gdp_per_capita:en]." }), true);
    expect(unchecked.body).toMatchObject({ mode: "sources", reason: "unchecked", debug: { best: 0.8 } });
    // evaluation only: the rejected draft and the checker's reasons, so a person can read why it failed
    const dbg = (unchecked.body as { debug: { draft: string; failures: unknown[] } }).debug;
    expect(dbg.draft).toBe("It was $1 [card:cma:999:gdp_per_capita:en].");
    expect(dbg.failures.length).toBeGreaterThan(0);
    const plain = await handleAsk(body, "k", deps({ generate: async () => "It was $1 [card:cma:999:gdp_per_capita:en]." }), false);
    expect("debug" in plain.body).toBe(false);
    expect(JSON.stringify(plain.body)).not.toContain("It was $1");
  });
  it("adds no debug on responses where no score was computed, even with the flag set", async () => {
    const bad = await handleAsk({ question: "" }, "k", deps(), true);
    expect("debug" in bad.body).toBe(false);
    const limited = await handleAsk(body, "k", deps({ limit: async () => false }), true);
    expect("debug" in limited.body).toBe(false);
    const boom = await handleAsk(body, "k", deps({ embed: async () => { throw new Error("x"); } }), true);
    expect("debug" in boom.body).toBe(false);
  });
  it("rejects a bad body with 400 and no sources", async () => {
    const r = await handleAsk({ question: "" }, "k", deps());
    expect(r.status).toBe(400);
    expect(r.body).toMatchObject({ sources: [] });
  });
  it("rate-limits with 429", async () => {
    const r = await handleAsk(body, "k", deps({ limit: async () => false }));
    expect(r.status).toBe(429);
    expect(r.body).toMatchObject({ mode: "sources", reason: "rate_limited", sources: [] });
  });
  it("falls back to sources when nothing is relevant", async () => {
    const r = await handleAsk(body, "k", deps({ vectorSearch: async () => [{ vid: "v1", score: 0.1 }] }));
    expect(r.body).toMatchObject({ mode: "sources", reason: "no_match" });
  });
  it("falls back to sources when the model says NO_ANSWER", async () => {
    const r = await handleAsk(body, "k", deps({ generate: async () => "NO_ANSWER" }));
    expect(r.body).toMatchObject({ mode: "sources", reason: "no_match" });
  });
  it("falls back to sources when the checker fails", async () => {
    const r = await handleAsk(body, "k", deps({ generate: async () => "Testville's GDP per person was $70,000 [card:cma:999:gdp_per_capita:en]." }));
    expect(r.body).toMatchObject({ mode: "sources", reason: "unchecked" });
    expect(r.body.sources[0]?.id).toBe(card.id);
  });
  it("falls back to sources when the model cites an entry it was not given", async () => {
    const r = await handleAsk(body, "k", deps({ generate: async () => "Testville's GDP per person was $64,853 in 2022 [card:cma:000:gdp_per_capita:en]." }));
    expect(r.body).toMatchObject({ mode: "sources", reason: "unchecked" });
  });
  it("uses full-text search only when the daily allowance is near", async () => {
    let embedded = false;
    const r = await handleAsk(body, "k", deps({ spent: async () => 9000, embed: async () => { embedded = true; return [0]; } }));
    expect(embedded).toBe(false);
    expect(r.body).toMatchObject({ mode: "sources", reason: "allowance" });
    expect(r.body.sources[0]?.id).toBe(card.id);
  });
  it("treats a Workers AI quota error as allowance", async () => {
    const r = await handleAsk(body, "k", deps({ generate: async () => { throw new Error("3036: account limited"); } }));
    expect(r.body).toMatchObject({ mode: "sources", reason: "allowance" });
    expect(r.body.sources[0]?.id).toBe(card.id);
  });
  it("treats a capacity error as busy", async () => {
    const r = await handleAsk(body, "k", deps({ generate: async () => { throw new Error("3040: Capacity temporarily exceeded"); } }));
    expect(r.body).toMatchObject({ mode: "sources", reason: "busy" });
  });
  it("returns sources on any other error", async () => {
    const r = await handleAsk(body, "k", deps({ generate: async () => { throw new Error("boom"); } }));
    expect(r.body).toMatchObject({ mode: "sources", reason: "error" });
  });
  it("returns an empty error response when retrieval and the D1 fallback both fail", async () => {
    const r = await handleAsk(body, "k", deps({ embed: async () => { throw new Error("boom"); }, entriesByVid: async () => { throw new Error("d1"); } }));
    expect(r.status).toBe(200);
    expect(r.body).toMatchObject({ mode: "sources", reason: "error", sources: [] });
  });
  it("adds the selected region's cards even when vector scores are low", async () => {
    const r = await handleAsk({ ...body, region: "999", lens: "economy_gdp" }, "k",
      deps({ vectorSearch: async () => [], textSearch: async () => [], regionCards: async () => [card] }));
    expect(r.body.mode).toBe("answer");
  });
  it("rejects an unknown region", async () => {
    expect((await handleAsk({ ...body, region: "998" }, "k", deps({ regionExists: async () => false }))).status).toBe(400);
  });
  it("records the Neuron estimate after generating", async () => {
    let spend = 0;
    await handleAsk(body, "k", deps({ addSpend: async (n) => { spend += n; } }));
    expect(spend).toBeGreaterThan(0);
  });
  it("records spend when generation throws a non-quota error (I2)", async () => {
    let spend = 0;
    await handleAsk(body, "k", deps({ addSpend: async (n) => { spend += n; }, generate: async () => { throw new Error("boom"); } }));
    expect(spend).toBeGreaterThan(0);
  });
  it("records nothing for generation when the error is an allowance rejection (I2)", async () => {
    const calls: number[] = [];
    await handleAsk(body, "k", deps({ addSpend: async (n) => { calls.push(n); }, generate: async () => { throw new Error("4006: daily free allocation exhausted"); } }));
    expect(calls).toHaveLength(1);   // the embedding only
  });
  it("records the embedding estimate even when the question ends as no_match (I2)", async () => {
    let spend = 0;
    await handleAsk(body, "k", deps({ addSpend: async (n) => { spend += n; }, vectorSearch: async () => [{ vid: "v1", score: 0.1 }] }));
    expect(spend).toBeGreaterThan(0);
  });
  it("records the embedding estimate when embed throws a non-quota error, not for a quota error (I2)", async () => {
    let spend = 0;
    await handleAsk(body, "k", deps({ addSpend: async (n) => { spend += n; }, embed: async () => { throw new Error("boom"); } }));
    expect(spend).toBeGreaterThan(0);
    spend = 0;
    await handleAsk(body, "k", deps({ addSpend: async (n) => { spend += n; }, embed: async () => { throw new Error("3036: account limited"); } }));
    expect(spend).toBe(0);
  });
  it("still returns the checked answer when addSpend rejects (I1)", async () => {
    const r = await handleAsk(body, "k", deps({ addSpend: async () => { throw new Error("429 Too many requests"); } }));
    expect(r.status).toBe(200);
    expect(r.body.mode).toBe("answer");
  });
  it("does not classify a failing spend write as busy when generation fails otherwise (I1)", async () => {
    const r = await handleAsk(body, "k", deps({ addSpend: async () => { throw new Error("429 Too many requests"); }, generate: async () => { throw new Error("boom"); } }));
    expect(r.body).toMatchObject({ mode: "sources", reason: "error" });
  });
  it("writes spend once per request: the embedding and generation estimates summed (final review I1)", async () => {
    const calls: number[] = [];
    await handleAsk(body, "k", deps({ addSpend: async (n) => { calls.push(n); } }));
    const prompt = buildMessages({ question: body.question, lang: "en", region: null, lens: null }, [card])
      .reduce((n, m) => n + m.content.length, 0);
    expect(calls).toEqual([estimateEmbedNeurons(body.question.length) + estimateGenNeurons(MODELS["@cf/google/gemma-4-26b-a4b-it"]!, prompt, MAX_OUTPUT_TOKENS)]);
  });
  it("writes spend once when generation fails with a non-quota error (final review I1)", async () => {
    const calls: number[] = [];
    await handleAsk(body, "k", deps({ addSpend: async (n) => { calls.push(n); }, generate: async () => { throw new Error("boom"); } }));
    expect(calls).toHaveLength(1);
  });
  it("writes no spend when nothing was attempted (final review I1)", async () => {
    const calls: number[] = [];
    await handleAsk(body, "k", deps({ addSpend: async (n) => { calls.push(n); }, spent: async () => 1e9 }));
    expect(calls).toEqual([]);
  });
  it("puts same-language entries first before the context cut (final review I3)", async () => {
    const mk = (i: number, lang: "en" | "fr"): Entry => ({ ...card, id: `method:x:${i}:${lang}`, vid: `w${i}`, kind: "method", lang,
      region: null, level: null, measure: null, status: null, text: `Passage ${i}.` });
    const all = [...Array.from({ length: 10 }, (_, i) => mk(i, "fr")), mk(10, "en"), mk(11, "en")];
    let seen: string[] = [];
    await handleAsk(body, "k", deps({
      vectorSearch: async () => all.map((e, i) => ({ vid: e.vid, score: 0.9 - i * 0.01 })), textSearch: async () => [],
      entriesByVid: async (vids) => all.filter((e) => vids.includes(e.vid)),
      generate: async (m) => { seen = [...m[1]!.content.matchAll(/\[(method:x:\d+:(?:en|fr))\]/g)].map((x) => x[1]!); return "NO_ANSWER"; },
    }));
    expect(seen.slice(0, 2)).toEqual(["method:x:10:en", "method:x:11:en"]);
    expect(seen).toHaveLength(8);
    expect(seen.slice(2)).toEqual(["method:x:0:fr", "method:x:1:fr", "method:x:2:fr", "method:x:3:fr", "method:x:4:fr", "method:x:5:fr"]);
  });
  it("puts the region's summary cards first when no lens is set (final review M4)", async () => {
    const rc = (m: string): Entry => ({ ...card, id: `card:cma:999:${m}:en`, vid: m, measure: m });
    const cards = ["ai", "business_locations_per_1k", "chain", "gdp_musd", "gdp_per_capita", "patents_per_100k", "population"].map(rc);
    let order: string[] = [];
    await handleAsk({ ...body, region: "999" }, "k", deps({
      regionCards: async () => cards, vectorSearch: async () => [], textSearch: async () => [], entriesByVid: async () => [],
      generate: async (m) => { order = [...m[1]!.content.matchAll(/\[card:cma:999:(\w+):en\]/g)].map((x) => x[1]!); return "NO_ANSWER"; },
    }));
    expect(order).toEqual(["chain", "population", "gdp_per_capita", "gdp_musd"]);
  });
  it("treats a NO_ANSWER near-miss as no_match (M2)", async () => {
    for (const a of ["NO_ANSWER.", "  NO_ANSWER\nThe entries say nothing", "NO_ANSWER: nothing [card:cma:999:gdp_per_capita:en]",
                     "The provided entries do not state why city-level venture capital is not shown. [NO_ANSWER]"]) {
      const r = await handleAsk(body, "k", deps({ generate: async () => a }));
      expect(r.body).toMatchObject({ mode: "sources", reason: "no_match" });
    }
  });
  it("re-checks the allowance with the real prompt size before generating (M3)", async () => {
    let generated = false;
    const big: Entry = { ...card, text: `${card.text} ${"x".repeat(40000)}` };
    const r = await handleAsk(body, "k", deps({ spent: async () => 8900, entriesByVid: async () => [big], generate: async () => { generated = true; return "x"; } }));
    expect(generated).toBe(false);
    expect(r.body).toMatchObject({ mode: "sources", reason: "allowance" });
  });
  it("returns the error response when the rate limiter throws (M4)", async () => {
    const r = await handleAsk(body, "k", deps({ limit: async () => { throw new Error("limiter down"); } }));
    expect(r.status).toBe(200);
    expect(r.body).toMatchObject({ mode: "sources", reason: "error", sources: [] });
  });
});

describe("Worker entry", () => {
  const env = (over: Partial<Env> = {}) => ({ ASK_ENABLED: "false", ASSETS: { fetch: async () => new Response("asset") }, ...over }) as unknown as Env;
  const post = (path = "/api/ask") => new Request(`https://x.test${path}`, { method: "POST", body: "{}" });
  it("returns 404 on /api/ask unless ASK_ENABLED is exactly \"true\"", async () => {
    expect((await worker.fetch(post(), env())).status).toBe(404);
    expect((await worker.fetch(post(), env({ ASK_ENABLED: "TRUE" }))).status).toBe(404);
    expect((await worker.fetch(post(), env({ ASK_ENABLED: "" }))).status).toBe(404);
  });
  it("passes other paths to assets", async () => {
    expect(await (await worker.fetch(post("/"), env())).text()).toBe("asset");
  });
  const on = (over: Partial<Env> = {}) => env({ ASK_ENABLED: "true", GEN_MODEL: "@cf/google/gemma-4-26b-a4b-it", MIN_SCORE: "0.45", ...over });
  it("returns the JSON error shape when the Worker's dependencies cannot be built (M4)", async () => {
    const r = await worker.fetch(post(), on({ GEN_MODEL: "nope" }));
    expect(r.status).toBe(500);
    expect(await r.json()).toEqual({ mode: "sources", reason: "error", sources: [] });
  });
  const valid = JSON.stringify({ question: "ok", lang: "en", region: null, lens: null, pad: "x".repeat(5000) });
  it("rejects an oversized body before reading it, by Content-Length (M4)", async () => {
    const req = new Request("https://x.test/api/ask", { method: "POST", headers: { "Content-Length": "5000" }, body: valid });
    const r = await worker.fetch(req, on());
    expect(r.status).toBe(400);
    expect(await r.json()).toEqual({ mode: "sources", reason: "error", sources: [] });
  });
  it("rejects an oversized body with no Content-Length (M4)", async () => {
    const r = await worker.fetch(new Request("https://x.test/api/ask", { method: "POST", body: valid }), on());
    expect(r.status).toBe(400);
  });
  it("orders the selected region's cards deterministically (M5)", async () => {
    const sqls: string[] = [];
    const stmt = { bind: () => ({ first: async () => ({}), all: async () => ({ results: [] }) }) };
    const req = new Request("https://x.test/api/ask", { method: "POST",
      body: JSON.stringify({ question: "tell me about this place", lang: "en", region: "999", lens: null }) });
    await worker.fetch(req, on({
      DB: { prepare: (sql: string) => { sqls.push(sql); return stmt; } } as unknown as Env["DB"],
      ASK_LIMITER: { limit: async () => ({ success: true }) } as unknown as Env["ASK_LIMITER"],
      KV: { get: async () => null, put: async () => undefined } as unknown as Env["KV"],
      AI: { run: async () => ({ data: [[0.1]] }) } as unknown as Env["AI"],
      VEC: { query: async () => ({ matches: [] }) } as unknown as Env["VEC"],
    }));
    const sql = sqls.find((x) => x.includes("kind = 'card'"));
    expect(sql).toMatch(/ORDER BY id\s*$/);
  });
  it("returns debug.best only when EVAL is exactly \"true\"", async () => {
    const mk = (evalFlag?: string) => on({ ...(evalFlag === undefined ? {} : { EVAL: evalFlag }),
      DB: { prepare: () => ({ bind: () => ({ first: async () => ({}), all: async () => ({ results: [] }) }) }) } as unknown as Env["DB"],
      ASK_LIMITER: { limit: async () => ({ success: true }) } as unknown as Env["ASK_LIMITER"],
      KV: { get: async () => null, put: async () => undefined } as unknown as Env["KV"],
      AI: { run: async () => ({ data: [[0.1]] }) } as unknown as Env["AI"],
      VEC: { query: async () => ({ matches: [{ id: "v1", score: 0.3 }] }) } as unknown as Env["VEC"] });
    const ask = () => new Request("https://x.test/api/ask", { method: "POST", body: JSON.stringify({ question: "hello", lang: "en", region: null, lens: null }) });
    expect(await (await worker.fetch(ask(), mk("true"))).json()).toMatchObject({ debug: { best: 0.3 } });
    for (const v of [undefined, "false", "TRUE"]) expect("debug" in ((await (await worker.fetch(ask(), mk(v))).json()) as object)).toBe(false);
  });
  it("rejects non-POST when enabled", async () => {
    const r = await worker.fetch(new Request("https://x.test/api/ask"), env({ ASK_ENABLED: "true" }));
    expect(r.status).toBe(405);
  });
});

describe("validate", () => {
  it("accepts a good body and trims", () => {
    expect(validate({ question: " hi ", lang: "fr", region: "001", lens: "economy_gdp" })).toEqual({ question: "hi", lang: "fr", region: "001", lens: "economy_gdp" });
  });
  it.each([
    [null], ["x"], [{ question: "x".repeat(501), lang: "en" }], [{ question: "x", lang: "de" }],
    [{ question: "x", lang: "en", region: "abc" }], [{ question: "x", lang: "en", lens: "nope" }],
    [{ question: "x", lang: "en", lens: "constructor" }], [{ question: "x", lang: "en", lens: "__proto__" }],
  ])("rejects %j", (b) => expect(validate(b)).toBeNull());
});

describe("retrieval helpers", () => {
  it("builds a quoted OR query and null for no words", () => {
    expect(ftsQuery("GDP in Montréal?")).toBe('"gdp" OR "in" OR "montréal"');
    expect(ftsQuery("? !")).toBeNull();
  });
  it("fuses ranked lists", () => {
    expect(rrf([["a", "b"], ["b", "c"]])[0]).toBe("b");
  });
});

describe("models and generation", () => {
  it("estimates Neurons including the embedding", () => {
    expect(estimateNeurons(MODELS["@cf/google/gemma-4-26b-a4b-it"]!, 4000, 400)).toBe(Math.ceil((1000 * 9091 + 400 * 27273) / 1e6 + (1000 * 1075) / 1e6));
  });
  it("extracts text from both response shapes and strips think blocks", () => {
    expect(extractText({ response: "a" })).toBe("a");
    expect(extractText({ choices: [{ message: { content: "<think>x</think>b" } }] })).toBe("b");
    expect(extractText(null)).toBe("");
  });
  it("strips reasoning up to the last </think> and drops an unclosed <think> (M1)", () => {
    expect(extractText({ response: "reasoning</think>answer" })).toBe("answer");
    expect(extractText({ response: "<think>a</think>b<think>c</think>answer" })).toBe("answer");
    expect(extractText({ response: "<think>cut off" })).toBe("");
    expect(extractText({ response: "ok text <think>cut off" })).toBe("ok text");
  });
  const has = (s: string, ...re: RegExp[]) => re.forEach((r) => expect(s).toMatch(r));
  it("puts the answering rules in the English prompt", () => {
    const sys = buildMessages({ question: "q", lang: "en", region: null, lens: null }, [card])[0]!.content;
    has(sys, /exactly as written/, /≈/, /units/, /per 100,000 people/, /year or period/, /Never describe trends/, /grew, rose, fell, held steady, fast-growing/,
      /Never rank places/, /compare places unless an entry states it/, /both values without judging/, /ends with the \[id\]/, /No uncited sentences/, /NO_ANSWER/);
  });
  it("puts the answering rules in the French prompt", () => {
    const sys = buildMessages({ question: "q", lang: "fr", region: null, lens: null }, [card])[0]!.content;
    has(sys, /exactement comme il est écrit/, /≈/, /unités/, /pour 100 000 habitants/, /année ou la période/, /Ne décrivez jamais de tendance/, /a augmenté, a progressé, a reculé, est resté stable, en forte croissance/,
      /Ne classez jamais/, /ne comparez pas les lieux sauf si une entrée le dit/, /les deux valeurs sans les juger/, /se termine par l'\[id\]/, /Aucune phrase sans citation/, /NO_ANSWER/);
  });
  it("shows each entry as [id] title and text", () => {
    const user = buildMessages({ question: "Why?", lang: "en", region: null, lens: null }, [card])[1]!.content;
    expect(user).toContain(`[${card.id}] ${card.title}\n${card.text}`);
    expect(user).toContain("Question: Why?");
  });
});
