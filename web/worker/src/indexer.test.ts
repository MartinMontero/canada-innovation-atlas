import { describe, expect, it } from "vitest";
import indexer, { isLocal, vidOf } from "./indexer";

const entry = (id: string) => ({ id, kind: "card", lang: "en", title: "t", text: "x", url: "u", vintage: "v",
  region: null, level: null, measure: null, status: null, licence: "l", hash: "h" });

function fakeEnv() {
  const calls = { vec: [] as unknown[][], stmts: 0, deleted: [] as string[], sql: [] as string[], bound: [] as unknown[][], embed: [] as string[][] };
  const env = {
    AI: { run: async (_m: string, i: { text: string[] }) => { calls.embed.push(i.text); return { data: i.text.map(() => [0.1, 0.2, 0.3]) }; } },
    VEC: { upsert: async (v: unknown[]) => { calls.vec.push(v); }, deleteByIds: async (ids: string[]) => { calls.deleted.push(...ids); } },
    DB: {
      prepare: (q: string) => ({ bind: (...a: unknown[]) => { calls.stmts++; calls.sql.push(q); calls.bound.push(a); return {}; }, all: async () => ({ results: [{ id: "a", hash: "h1" }] }) }),
      batch: async (_s: unknown[]) => [],
    },
  };
  return { env: env as never, calls };
}
const H = { "X-Atlas-Indexer": "1" };
const post = (path: string, body: unknown) => new Request(`http://127.0.0.1:8788${path}`, { method: "POST", headers: H, body: JSON.stringify(body) });
const get = (path: string) => new Request(`http://127.0.0.1:8788${path}`, { headers: H });

describe("indexer", () => {
  it("makes 40-character vector ids", async () => {
    const v = await vidOf("method:docs/PRESERVATION.md:a-very-long-heading-anchor-that-would-not-fit:0:en");
    expect(v).toMatch(/^[0-9a-f]{40}$/);
  });
  it("is stable", async () => expect(await vidOf("x")).toBe(await vidOf("x")));
  it("only answers local requests", () => {
    expect(isLocal(new Request("http://127.0.0.1:8788/hashes"))).toBe(true);
    expect(isLocal(new Request("http://localhost:8788/hashes"))).toBe(true);
    expect(isLocal(new Request("http://[::1]:8788/hashes"))).toBe(true);
    expect(isLocal(new Request("https://example.workers.dev/hashes"))).toBe(false);
  });
  it("404s non-local requests", async () => {
    const r = await indexer.fetch(new Request("https://example.workers.dev/hashes"), fakeEnv().env);
    expect(r.status).toBe(404);
  });
  it("returns id to hash on /hashes", async () => {
    const r = await indexer.fetch(get("/hashes"), fakeEnv().env);
    expect(await r.json()).toEqual({ a: "h1" });
  });
  it("upserts up to 50 and reports the count", async () => {
    const { env, calls } = fakeEnv();
    const r = await indexer.fetch(post("/upsert", Array.from({ length: 50 }, (_, i) => entry(`e${i}`))), env);
    expect(await r.json()).toEqual({ upserted: 50 });
    expect(calls.vec[0]).toHaveLength(50);
    expect(calls.stmts).toBe(50);
  });
  it("rejects batches over 50", async () => {
    const r = await indexer.fetch(post("/upsert", Array.from({ length: 51 }, (_, i) => entry(`e${i}`))), fakeEnv().env);
    expect(r.status).toBe(400);
  });
  it("deletes by vid and reports the count", async () => {
    const { env, calls } = fakeEnv();
    const r = await indexer.fetch(post("/delete", { ids: ["a", "b"] }), env);
    expect(await r.json()).toEqual({ deleted: 2 });
    expect(calls.deleted).toEqual([await vidOf("a"), await vidOf("b")]);
  });
  it("requires the X-Atlas-Indexer header on every route", async () => {
    for (const p of ["/hashes", "/dims"]) {
      const r = await indexer.fetch(new Request(`http://127.0.0.1:8788${p}`), fakeEnv().env);
      expect(r.status).toBe(404);
    }
  });
  it("rejects requests that carry an Origin, with no CORS headers", async () => {
    const r = await indexer.fetch(new Request("http://127.0.0.1:8788/hashes", { headers: { ...H, Origin: "https://evil.example" } }), fakeEnv().env);
    expect(r.status).toBe(404);
    expect(r.headers.get("access-control-allow-origin")).toBeNull();
  });
  it("rejects OPTIONS", async () => {
    const r = await indexer.fetch(new Request("http://127.0.0.1:8788/delete", { method: "OPTIONS", headers: H }), fakeEnv().env);
    expect(r.status).toBe(404);
  });
  it("a simple text/plain POST without the header touches nothing", async () => {
    const { env, calls } = fakeEnv();
    const r = await indexer.fetch(new Request("http://127.0.0.1:8788/delete", { method: "POST", headers: { "Content-Type": "text/plain" },
      body: JSON.stringify({ ids: ["a"] }) }), env);
    expect(r.status).toBe(404);
    expect(calls.deleted).toEqual([]);
    expect(calls.stmts).toBe(0);
  });
  it("upserts with ON CONFLICT, matching vids, and the title+text embed input", async () => {
    const { env, calls } = fakeEnv();
    await indexer.fetch(post("/upsert", [entry("e1")]), env);
    expect(calls.sql[0]).toContain("ON CONFLICT(id) DO UPDATE");
    expect(calls.sql[0]).not.toContain("REPLACE");
    const vid = await vidOf("e1");
    expect((calls.vec[0] as { id: string }[])[0]!.id).toBe(vid);
    expect(calls.bound[0]![1]).toBe(vid);
    expect(calls.embed[0]).toEqual(["t\nx"]);
  });
  it("returns JSON 500 when the embedding count mismatches", async () => {
    const { env } = fakeEnv();
    (env as { AI: { run: unknown } }).AI.run = async () => ({ data: [] });
    const r = await indexer.fetch(post("/upsert", [entry("e1")]), env);
    expect(r.status).toBe(500);
    expect(await r.json()).toHaveProperty("error");
  });
});
