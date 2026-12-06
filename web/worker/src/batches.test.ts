import { describe, expect, it } from "vitest";
import { batches, estTokens, MAX_TOKENS } from "../scripts/batches";

const e = (chars: number) => ({ title: "", text: "x".repeat(chars) });

describe("upsert batches", () => {
  it("caps items per batch", () => {
    expect(batches(Array.from({ length: 120 }, () => e(10))).map((b) => b.length)).toEqual([50, 50, 20]);
  });
  it("caps estimated tokens per batch", () => {
    const big = Array.from({ length: 50 }, () => e(3000));      // 1,200 est. tokens each
    const out = batches(big);
    expect(out.length).toBeGreaterThan(1);
    for (const b of out) expect(b.length * Math.max(...b.map(estTokens))).toBeLessThanOrEqual(MAX_TOKENS);
    expect(out.flat()).toHaveLength(50);
  });
  it("counts padding to the longest entry, not the sum", () => {
    // 38 short entries plus one of 1,940 est. tokens: the sum fits, but 39 x 1,940 does not
    const mix = [...Array.from({ length: 38 }, () => e(200)), e(4850)];
    const out = batches(mix);
    expect(out.length).toBeGreaterThan(1);
    for (const b of out) expect(b.length * Math.max(...b.map(estTokens))).toBeLessThanOrEqual(MAX_TOKENS);
  });
  it("keeps an oversized single entry in its own batch", () => {
    expect(batches([e(10), e(100_000), e(10)]).map((b) => b.length)).toEqual([1, 1, 1]);
  });
});
