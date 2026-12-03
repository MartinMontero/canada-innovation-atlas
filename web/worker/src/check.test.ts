import { describe, expect, it } from "vitest";
import { check } from "./check";
import { extractNumbers, sameNumber } from "./numbers";
import type { Entry } from "./types";

const E = (id: string, text: string, extra: Partial<Entry> = {}): Entry => ({ id, vid: id, kind: "card", lang: "en", title: id,
  text, url: "data/regions.json", vintage: "", region: "999", level: "cma", measure: "m", status: "ok", ...extra });

const NB = " ";   // NO-BREAK SPACE: what Intl fr-CA emits as the group separator and before colons
const NN = " ";   // NARROW NO-BREAK SPACE: fr-FR group separator, accepted too

const given = new Map<string, Entry>([
  ["a", E("a", "Testville (Census metropolitan area, Testland). GDP per person ($): 64,853 (2022). Source: 00-00-0000-01.")],
  ["b", E("b", "Exampleton (Census agglomeration, Testland). GDP per person ($): ≈ 51,200 (2022). This value is an estimate (≈).", { status: "estimated" })],
  ["c", E("c", "Testville (Census metropolitan area, Testland). Patents per 100k: Not available.", { status: "blocked" })],
  ["d", E("d", "Testville. Research works per 100k (2021–25): 1,234.5 (2021-2025).")],
  ["f", E("f", "Testville (RMR, Testland). PIB par habitant ($) : 64 853 (2022).", { lang: "fr" })],
  ["g", E("g", "Exampleton. Research works per 100k (2021–25): 980.2 (2021-2025).")],
  ["p", E("p", "The fund provides $1.2 billion over five years starting in 2028-29.", { kind: "policy", status: null, region: null, level: null })],
  ["m", E("m", "Missing values are shown as N/A and are never counted as zero.", { kind: "method", status: null, region: null, level: null })],
  // Real card shapes (fictional place): FR with NBSP before colons and as group separator, table ids, period "2026-06".
  ["r", E("r", `Testville (Région métropolitaine de recensement, Testland). Établissements employeurs pour 1${NB}000 hab.${NB}: 32,5 (2026-06 / pop. 2025). Source${NB}: 33-10-1176-01 / 17-10-0148-01.`, { lang: "fr" })],
  ["s", E("s", "Testville (Census metropolitan area, Testland). Employer establishments per 1,000 pop.: 32.5 (2026-06 / pop. 2025). Source: 33-10-1176-01 / 17-10-0148-01.")],
  ["t", E("t", `Testville (Région métropolitaine de recensement, Testland). Population${NB}: 1${NN}234${NN}567 (2025). Source${NB}: 17-10-0148-01.`, { lang: "fr" })],
  ["u", E("u", "Testville (Census metropolitan area, Testland). Population: 243,478 (2025). Source: 17-10-0148-01.")],
]);

const ok = (answer: string, lang: "en" | "fr" = "en") => expect(check(answer, lang, given), answer).toEqual([]);
const bad = (answer: string, rule: number, lang: "en" | "fr" = "en") =>
  expect(check(answer, lang, given).map((f) => f.rule), answer).toContain(rule);

describe("numbers", () => {
  it("parses EN thousands and decimals", () => expect(extractNumbers("64,853 and 1,234.5", "en").map((n) => n.value)).toEqual([64853, 1234.5]));
  it("parses FR thin spaces and decimal comma", () => expect(extractNumbers("64 853 et 1 234,5", "fr").map((n) => n.value)).toEqual([64853, 1234.5]));
  it("scales words and letters", () => {
    expect(extractNumbers("$1.2 billion", "en")[0]?.value).toBe(1.2e9);
    expect(extractNumbers("1,2 milliard $", "fr")[0]?.value).toBe(1.2e9);
    expect(extractNumbers("$3.4M", "en")[0]?.value).toBe(3.4e6);
  });
  it("flags ≈", () => expect(extractNumbers("≈ 51,200", "en")[0]?.approx).toBe(true));
  it("matches base with and without scale words", () => {
    const [x] = extractNumbers("64,853 million", "en"); const [y] = extractNumbers("64,853", "en");
    expect(sameNumber(x!, y!)).toBe(true);
  });
  it("parses NBSP and narrow NBSP group separators", () => {
    expect(extractNumbers(`1${NB}000 et 1${NN}234${NN}567,5`, "fr").map((n) => n.value)).toEqual([1000, 1234567.5]);
  });
  it("does not read table ids as numbers", () => expect(extractNumbers("Source: 33-10-1176-01.", "en")).toEqual([]));
});

describe("rule 1: every factual sentence cites a known entry", () => {
  it("passes a cited sentence", () => ok("Testville's GDP per person was $64,853 in 2022 [a]."));
  it("passes two citations", () => ok("Testville's GDP per person was $64,853 in 2022 [a][d]."));
  it("passes a short uncited framing clause", () => ok("Here is what the atlas shows. Testville's GDP per person was $64,853 in 2022 [a]."));
  it("fails an uncited answer", () => bad("Testville's GDP per person was $64,853 in 2022.", 1));
  it("fails an unknown id", () => bad("Testville's GDP per person was $64,853 in 2022 [zzz].", 1));
  it("fails an uncited factual sentence before a cited one", () => bad("Testville grew fast in 2022. Its GDP per person was $64,853 [a].", 1));
  it("fails trailing text with a number", () => bad("Testville's GDP per person was $64,853 [a]. It ranked 3.", 1));
  it("does not split on St. abbreviations", () => ok("St. Testville's GDP per person was $64,853 in 2022 [a]."));
});

describe("rule 2: numbers come from cited entries", () => {
  it("fails an invented number", () => bad("Testville's GDP per person was $65,000 in 2022 [a].", 2));
  it("fails a number from an uncited entry", () => bad("Exampleton's research works per 100k were 980.2 [a].", 2));
  it("fails a rounded number", () => bad("Testville had about 1,235 research works per 100k [d].", 2));
  it("fails a computed difference", () => bad("Testville is 254.3 works ahead of Exampleton [d][g].", 2));
  it("passes French formatting", () => ok("Le PIB par habitant de Testville était de 64 853 $ en 2022 [f].", "fr"));
  it("passes a cross-language number", () => ok("Le PIB par habitant de Testville était de 64 853 $ en 2022 [a].", "fr"));
  it("passes a policy amount with scale word", () => ok("The fund provides $1.2 billion over five years starting in 2028-29 [p]."));
  it("fails a converted amount", () => bad("The fund provides $1,200 million [p].", 2));
  it("passes years in a range as written", () => ok("Testville had 1,234.5 research works per 100k in 2021-2025 [d]."));
  it("fails a year that is not in the entry", () => bad("Testville's GDP per person was $64,853 in 2023 [a].", 2));
  it("ignores digits inside citation ids", () => ok("Testville's GDP per person was $64,853 in 2022 [a]."));
});

describe("rule 3: estimates stay estimates", () => {
  it("passes ≈ kept", () => ok("Exampleton's GDP per person was ≈ 51,200 in 2022 [b]."));
  it("fails ≈ dropped", () => bad("Exampleton's GDP per person was 51,200 in 2022 [b].", 3));
  it("fails calling an estimate measured", () => bad("Exampleton's measured GDP per person was ≈ 51,200 [b].", 3));
  it("fails calling an estimate exact", () => bad("Exampleton's GDP per person was exactly ≈ 51,200 [b].", 3));
});

describe("rule 4: N/A is never a number", () => {
  it("passes saying not available", () => ok("Patents per 100k are not available for Testville [c]."));
  it("fails zero for N/A", () => bad("Testville has zero patents per 100k [c].", 4));
  it("fails a number for N/A", () => bad("Testville has 0 patents per 100k [c].", 2));
  it("fails 'none' in French", () => bad("Testville n'a aucun brevet [c].", 4, "fr"));
  it("passes the method rule about N/A", () => ok("Missing values are shown as N/A and are never counted as zero [m]."));
});

describe("rule 5: no ranks or comparisons the cards do not state", () => {
  it("fails a superlative", () => bad("Testville has the highest GDP per person, $64,853 [a].", 5));
  it("fails a French superlative", () => bad("Testville a le PIB par habitant le plus élevé, 64 853 $ [f].", 5, "fr"));
  it("fails 'first'", () => bad("Testville ranks first with $64,853 [a].", 5));
  it("passes a comparison with both values cited", () => ok("Testville's research works per 100k (1,234.5) are higher than Exampleton's (980.2) [d][g]."));
  it("fails a comparison with one value", () => bad("Testville's GDP per person of $64,853 is higher than Exampleton's [a].", 5));
  it("fails a comparison against an estimate-free uncited place", () => bad("Testville produces more research than Exampleton [d].", 5));
});

describe("format", () => {
  it("fails an empty answer", () => bad("", 1));
  it("fails NO_ANSWER sentinel passed to check", () => bad("NO_ANSWER", 1));
});

describe("real card formats", () => {
  it("passes an FR answer quoting 32,5 and 1 000 from an FR card", () =>
    ok(`Testville compte 32,5 établissements employeurs pour 1 000 habitants (2026-06) [r].`, "fr"));
  it("passes quoting with NBSP separators", () => ok(`Testville compte 32,5 établissements pour 1${NB}000 habitants [r].`, "fr"));
  it("fails the rounded 33 even though 33 is a table-id fragment", () =>
    bad("Testville compte 33 établissements employeurs pour 1 000 habitants [r].", 2, "fr"));
  it("fails 32.5 written with a point in FR text citing an FR card", () =>
    bad("Testville compte 32.5 établissements employeurs pour 1 000 habitants [r].", 2, "fr"));
  it("passes an FR answer with a decimal comma citing the EN entry (32.5)", () =>
    ok("Testville compte 32,5 établissements employeurs pour 1 000 habitants [s].", "fr"));
  it("passes an EN answer citing the FR card (32,5)", () =>
    ok("Testville has 32.5 employer establishments per 1,000 population [r]."));
  it("passes quoting a table id that is in the entry", () => ok("Testville has 32.5 establishments per 1,000 pop. (table 33-10-1176-01) [s]."));
  it("fails quoting a table id that is not in the entry", () => bad("Testville has 32.5 establishments per 1,000 pop. (table 33-10-9999-01) [s].", 2));
  it("passes a population with narrow NBSP in the card and a regular space in the answer", () =>
    ok("Testville comptait 1 234 567 habitants en 2025 [t].", "fr"));
  it("passes a population with narrow NBSP in the answer", () => ok(`Testville comptait 1${NN}234${NN}567 habitants en 2025 [t].`, "fr"));
  it("fails a rounded population", () => bad("Testville had about 243,000 people in 2025 [u].", 2));
  it("passes an exact population", () => ok("Testville had 243,478 people in 2025 [u]."));
  it("fails a year not in the period", () => bad("Testville had 243,478 people in 2024 [u].", 2));
  it("fails a month not in the period", () => bad("Testville has 32.5 establishments per 1,000 pop. as of 2026-07 [s].", 2));
});
