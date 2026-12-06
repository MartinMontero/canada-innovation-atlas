import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

// Final review M5: the deployed configs keep logging off, Ask off by default and no evaluation flag.
const jsonc = (name: string) => JSON.parse(readFileSync(new URL(`../${name}`, import.meta.url), "utf8")
  .replace(/^\s*\/\/.*$/gm, "").replace(/\/\*[\s\S]*?\*\//g, "")) as { observability?: { enabled?: unknown }; vars?: Record<string, unknown> };

describe("wrangler configs", () => {
  for (const name of ["wrangler.jsonc", "wrangler.indexer.jsonc"])
    it(`${name} turns observability off`, () => expect(jsonc(name).observability?.enabled).toBe(false));
  it("wrangler.jsonc ships Ask disabled and without the EVAL var", () => {
    const vars = jsonc("wrangler.jsonc").vars ?? {};
    expect(vars.ASK_ENABLED).toBe("false");
    expect("EVAL" in vars).toBe(false);
  });
});
