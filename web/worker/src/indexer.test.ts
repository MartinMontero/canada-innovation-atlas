import { describe, expect, it } from "vitest";
import indexer, { isLocal, vidOf } from "./indexer";

const entry = (id: string) => ({ id, kind: "card", lang: "en", title: "t", text: "x", url: "u", vintage: "v",
  region: null, level: null, measure: null, status: null, licence: "l", hash: "h" });

function fakeEnv() {
  const calls = { vec: [] as unknown[][], stmts: 0, deleted: [] as string[] };
  const env = {
    AI: { run: async (_m: string, i: { text: string[] }) => ({ data: i.text.map(() => [0.1, 0.2, 0.3]) }) },
    VEC: { upsert: async (v: unknown[]) => { calls.vec.push(v); }, deleteByIds: async (ids: string[]) => { calls.deleted.push(...ids); } },
    DB: {
      prepare: (_q: string) => ({ bind: () => { calls.stmts++; return {}; }, all: async () => ({ results: [{ id: "a", hash: "h1" }] }) }),
      batch: async (_s: unknown[]) => [],
    },
  };
  return { env: env as never, calls };
}
const post = (path: string, body: unknown) => new Request(`http://127.0.0.1:8788${path}`, { method: "POST", body: JSON.stringify(body) });

describe("indexer", () => {
  it("makes 40-character vector ids", async () => {
    const v = await vidOf("method:docs/PRESERVATION.md:a-very-long-heading-anchor-that-would-not-fit:0:en");
    expect(v).toMatch(/^[0-9a-f]{40}$/);
  });
  it("is stable", async () => expect(await vidOf("x")).toBe(await vidOf("x")));
  it("only answers local requests", () => {
    expect(isLocal(new Request("http://127.0.0.1:8788/hashes"))).toBe(true);
    expect(isLocal(new Request("http://localhost:8788/hashes"))).toBe(true);
    expect(isLocal(new Request("https://example.workers.dev/hashes"))).toBe(false);
  });
  it("404s non-local requests", async () => {
    const r = await indexer.fetch(new Request("https://example.workers.dev/hashes"), fakeEnv().env);
    expect(r.status).toBe(404);
  });
  it("returns id to hash on /hashes", async () => {
    const r = await indexer.fetch(new Request("http://127.0.0.1:8788/hashes"), fakeEnv().env);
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
});
