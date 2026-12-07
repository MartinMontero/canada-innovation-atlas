import { existsSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { chunkWords, slug } from "./chunk";
import { buildMethods } from "./methods";

const words = (n: number, w = "word") => Array.from({ length: n }, () => w).join(" ");

describe("chunkWords", () => {
  it("joins short paragraphs and rebalances a short tail (300+150 would leave 150 under the minimum)", () => {
    const out = chunkWords([words(150), words(150), words(150)]);
    expect(out.map((c) => c.split(" ").length)).toEqual([225, 225]);
  });
  it("keeps every word and decimal when splitting a long paragraph (re-audit R4: 1.9% was cut to 9%)", () => {
    const long = Array.from({ length: 80 }, (_, i) => `Share ${i} is 1.9% of the total, see p. 4 for more.`).join(" ");
    const out = chunkWords([long]);
    expect(out.join(" ").split(/\s+/)).toEqual(long.split(/\s+/));
    expect(out.join(" ")).toContain("Share 79 is 1.9% of the total");
  });
  it("splits a paragraph longer than the maximum on sentence ends", () => {
    const long = Array.from({ length: 60 }, () => "One two three four five six seven eight nine ten.").join(" ");
    for (const c of chunkWords([long])) expect(c.split(" ").length).toBeLessThanOrEqual(400);
  });
});

describe("chunkWords tail", () => {
  it("merges a short tail into the previous passage when it fits", () => {
    const out = chunkWords([words(390), words(10)]);
    expect(out.map((c) => c.split(" ").length)).toEqual([400]);
  });
  it("rebalances when the merge would exceed the maximum", () => {
    const out = chunkWords([words(395), words(10)]);
    expect(out.length).toBe(2);
    for (const c of out) expect(c.split(" ").length).toBeGreaterThanOrEqual(200);
  });
  it("keeps a whole section under the minimum as one passage", () => {
    expect(chunkWords([words(30)]).length).toBe(1);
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
    // Changed by final review C1: the site does not serve docs/, so doc passages link to the public repository.
    expect(e?.url).toBe("https://github.com/MartinMontero/canada-innovation-atlas/blob/main/docs/STAGES.md#choices-and-substitutions");
  });
  it("links a doc's intro to the file and uses GitHub's heading anchors", () => {
    const md2 = "# T\n\nIntro words.\n\n## F10: population-weighted postal areas\n\nWords.\n\n## Result (build of 2026-11-30, $ millions)\n\nMore.\n";
    const o = buildMethods({ layers: {} as never, docs: [{ path: "docs/X.md", markdown: md2 }] }).filter((x) => x.id.startsWith("method:docs/X.md"));
    const base = "https://github.com/MartinMontero/canada-innovation-atlas/blob/main/docs/X.md";
    expect(o.map((x) => x.url)).toEqual([base, `${base}#f10-population-weighted-postal-areas`, `${base}#result-build-of-2026-11-30--millions`]);
  });
  it("includes displayed layer caveats", () => {
    expect(out.some((e) => e.id.startsWith("method:caveat:science"))).toBe(true);
  });
  it("keeps every passage at or under 400 words", () => {
    for (const e of out) expect(e.text.split(/\s+/).length).toBeLessThanOrEqual(400);
  });
});

describe("buildMethods hygiene", () => {
  it("dedupes ids deterministically and handles empty or colliding headings", () => {
    const md = "# T\n\nIntro words here.\n\n## Same\n\nOne.\n\n## Same\n\nTwo.\n\n## Intro\n\nThree.\n\n## !!!\n\nFour.\n";
    const out = buildMethods({ layers: {} as never, docs: [{ path: "docs/X.md", markdown: md }] }).filter((e) => e.id.startsWith("method:docs/X.md"));
    const ids = out.map((e) => e.id);
    expect(new Set(ids).size).toBe(ids.length);
    expect(ids).toContain("method:docs/X.md:same:0:en");
    expect(ids).toContain("method:docs/X.md:same-2:0:en");
    expect(ids).toContain("method:docs/X.md:section:0:en");
  });
  it("strips fenced code blocks from docs", () => {
    const md = "# T\n\n## A\n\nBefore text.\n\n```bash\nrm -rf secret_command\n```\n\nAfter text.\n";
    const out = buildMethods({ layers: {} as never, docs: [{ path: "docs/X.md", markdown: md }] });
    expect(out.some((e) => e.text.includes("secret_command"))).toBe(false);
    expect(out.some((e) => e.text.includes("After text"))).toBe(true);
  });
  it("links caveats and guide passages to the site root, not a data file", () => {
    const out = buildMethods({ layers: { science: { display: true, conditions: [], caveats: ["Caveat words."] } } as never, docs: [] });
    expect(out.find((e) => e.id.startsWith("method:caveat:"))?.url).toBe("./");
    expect(out.find((e) => e.id.startsWith("method:guide:"))?.url).toBe("./");
  });
});

describe("buildMethods over the real guide and docs", () => {
  const root = process.cwd();
  const layers = JSON.parse(readFileSync(`${root}/public/data/layers.json`, "utf8"));
  const names = ["STAGES", "GRANTS", "PRESERVATION"].filter((n) => existsSync(`${root}/../docs/${n}.md`));
  const docs = names.map((n) => ({ path: `docs/${n}.md`, markdown: readFileSync(`${root}/../docs/${n}.md`, "utf8") }));
  const out = buildMethods({ layers, docs });
  const guide = out.filter((e) => e.id.startsWith("method:guide:"));
  it("has unique ids", () => expect(new Set(out.map((e) => e.id)).size).toBe(out.length));
  it("keeps every passage within 5 to 400 words and free of URLs", () => {
    for (const e of out) {
      const n = e.text.trim().split(/\s+/).length;
      expect(n, e.id).toBeGreaterThanOrEqual(5);
      expect(n, e.id).toBeLessThanOrEqual(400);
      expect(e.text, e.id).not.toContain("http");
    }
  });
  it("includes READ.steps prose and excludes UI chrome and template strings", () => {
    expect(guide.some((e) => e.lang === "en" && e.text.includes("Every figure, with year and source."))).toBe(true);
    expect(guide.some((e) => e.lang === "fr" && e.text.includes("Chaque chiffre, avec année et source."))).toBe(true);
    for (const e of guide) {
      expect(e.text, e.id).not.toMatch(/\{[a-z]+\}/);
      expect(e.text, e.id).not.toContain("Read more");
      expect(e.text, e.id).not.toContain("Lire la suite");
    }
  });
  it("gives guide passages a human heading path", () => {
    const e = guide.find((x) => x.lang === "en" && x.title.includes("Counts, estimates and surveys"));
    expect(e?.title).toBe("Field guide › Reading the numbers › Counts, estimates and surveys");
    const f = guide.find((x) => x.lang === "fr" && x.title.includes("Dénombrements"));
    expect(f?.title).toBe("Guide pratique › Lire les chiffres › Dénombrements, estimations et enquêtes");
  });
});
