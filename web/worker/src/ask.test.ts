import { describe, expect, it } from "vitest";
import { handleAsk, type Deps } from "./ask";
import { buildMessages, extractText } from "./generate";
import worker from "./index";
import { MODELS, estimateNeurons } from "./models";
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
  it("does not record spend when generation throws", async () => {
    let spend = 0;
    await handleAsk(body, "k", deps({ addSpend: async (n) => { spend += n; }, generate: async () => { throw new Error("boom"); } }));
    expect(spend).toBe(0);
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
