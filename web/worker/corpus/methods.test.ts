import { describe, expect, it } from "vitest";
import { chunkWords, slug } from "./chunk";
import { buildMethods } from "./methods";

const words = (n: number, w = "word") => Array.from({ length: n }, () => w).join(" ");

describe("chunkWords", () => {
  it("joins short paragraphs up to the maximum", () => {
    const out = chunkWords([words(150), words(150), words(150)]);
    expect(out.map((c) => c.split(" ").length)).toEqual([300, 150]);
  });
  it("splits a paragraph longer than the maximum on sentence ends", () => {
    const long = Array.from({ length: 60 }, () => "One two three four five six seven eight nine ten.").join(" ");
    for (const c of chunkWords([long])) expect(c.split(" ").length).toBeLessThanOrEqual(400);
  });
});

describe("slug", () => {
  it("makes stable anchors", () => expect(slug("F10: population-weighted postal areas")).toBe("f10-population-weighted-postal-areas"));
});

describe("buildMethods", () => {
  const md = "# Title\n\nIntro text.\n\n## Choices and substitutions\n\nSome method words.\n";
  const out = buildMethods({ layers: { science: { display: true, conditions: [], caveats: ["Caveat words."] } } as never,
    docs: [{ path: "docs/STAGES.md", markdown: md }] });
  it("makes EN and FR guide passages", () => {
    expect(out.some((e) => e.id.startsWith("method:guide:") && e.lang === "en")).toBe(true);
    expect(out.some((e) => e.id.startsWith("method:guide:") && e.lang === "fr")).toBe(true);
  });
  it("splits docs by heading with anchors", () => {
    const e = out.find((x) => x.id.startsWith("method:docs/STAGES.md:choices-and-substitutions"));
    expect(e?.url).toBe("docs/STAGES.md#choices-and-substitutions");
  });
  it("includes displayed layer caveats", () => {
    expect(out.some((e) => e.id.startsWith("method:caveat:science"))).toBe(true);
  });
  it("keeps every passage at or under 400 words", () => {
    for (const e of out) expect(e.text.split(/\s+/).length).toBeLessThanOrEqual(400);
  });
});
