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
  ["s", E("s", "Testville (Census metropolitan area, Testland). Employer business locations per 1,000 pop.: 32.5 (2026-06 / pop. 2025). Source: 33-10-1176-01 / 17-10-0148-01.")],
  ["t", E("t", `Testville (Région métropolitaine de recensement, Testland). Population${NB}: 1${NN}234${NN}567 (2025). Source${NB}: 17-10-0148-01.`, { lang: "fr" })],
  ["u", E("u", "Testville (Census metropolitan area, Testland). Population: 243,478 (2025). Source: 17-10-0148-01.")],
  // fix round 1 fixtures
  ["gm", E("gm", "Testville (Census metropolitan area, Testland). GDP ($ millions): 9,719 (2022).")],
  ["k", E("k", "Testville (Census metropolitan area, Testland). Growth rate (%): -1.9 (2022).")],
  ["k2", E("k2", "Exampleton (Census agglomeration, Testland). Growth rate (%): −2.4 (2022).")],
  ["w", E("w", "Testville (Census metropolitan area, Testland). Score: 3 (2022).")],
  // Real card shape (fix2 R2-I5): the "(%)" label carries the unit, "top 10%" is the card's own phrase.
  ["x", E("x", "Testville (Census metropolitan area, Testland). Share in global top 10% cited (%): 18.2 (2021-2025). Source: OpenAlex distinct works (openalex_cma.py). Note: share of distinct works in the global top 10% cited")],
  // fix round 2 fixtures, real card shapes with fictional places
  ["pf", E("pf", `Testville (Région métropolitaine de recensement, Testland). Population${NB}: 243${NB}478 (2025). Source${NB}: 17-10-0148-01.`, { lang: "fr" })],
  ["vc", E("vc", "Testland. Venture capital investment ($ millions): 21 (YTD Q3 2026). Source: CVCA heat map.")],
  ["vcf", E("vcf", `Testland. Capital de risque (millions $)${NB}: 21 (cumul au T3 2026). Source${NB}: CVCA heat map.`, { lang: "fr" })],
  ["or", E("or", "Testville (Census metropolitan area, Testland). Business openings per 100 active (12 months): 50.6 (2025-09 to 2026-08). Source: 33-10-0270-01. Note: experimental, seasonally adjusted: openings in 12 months per 100 active businesses (first-time entrants are not published for CMAs)")],
  ["lm", E("lm", "Lower Mainland-Southwest (Economic region, Testland). Research works per 100k: 12.2 (2021-2025).", { level: "er" })],
  ["sj", E("sj", "Testville (Census metropolitan area, Testland). Research works per 100k: 5.5 (2021-2025).")],
  ["chn", E("chn", "Testville (Economic region, Testland). Innovation chain. Stage percentiles (0–100, median 50): Science: 80; Patents & IP: 89; Startups: Not available. Diagnosis: Not computable: missing Startups.", { measure: "chain", status: "na", level: "er" })],
  ["pol", E("pol", "Fund of $5 million over three years for 2 projects.", { kind: "policy", status: null, region: null, level: null })],
  ["tab", E("tab", "Renewal of NRC IRAP support for clean technology.\nRenouvellement du soutien du PARI du CNRC | … | 65 | 107 | 126 | – | 298 | Financement proposé au CNRC\nThe initiative received 40 projects in its first round.", { kind: "policy", lang: "fr", status: null, region: null, level: null })],
  ["v", E("v", "Testville (Census metropolitan area, Testland). Venture capital per 100k: Not available.", { status: "na" })],
  ["sec", E("sec", "The programme is described in §5.6 of the budget.", { kind: "policy", status: null, region: null, level: null })],
  ["pm", E("pm", "The fund provides $1,200,000 over two years.", { kind: "policy", status: null, region: null, level: null })],
  ["ch", E("ch", "Testville (Census metropolitan area, Testland). Innovation chain. Stage percentiles (0–100, median 50): Research 62; Patents 41. Outcome: science ahead of startups.", { measure: "chain" })],
  // fix round 3 fixtures
  ["gmf", E("gmf", `Testland. PIB (millions $)${NB}: 9${NB}719 (2022).`, { lang: "fr" })],
  ["lm3", E("lm3", "Lower Mainland-Southwest (Economic region, Testland). Research works per 100k: 3,130 (2021-2025).", { level: "er" })],
  ["gerd", E("gerd", "Testville (Census metropolitan area, Testland). Gross R&D spending (% of GDP): 1.3 (2023).")],
  ["gerdf", E("gerdf", `Testville (R\u00e9gion m\u00e9tropolitaine de recensement, Testland). D\u00e9penses brutes de R-D (% du PIB)${NB}: 1,3 (2023).`, { lang: "fr" })],
  ["pat", E("pat", "Testville (Census metropolitan area, Testland). Patents per 100k: 5.5 (2017-2021).")],
  // fix round 4 fixtures: real card text copied from data/processed/chat/corpus.jsonl where a ruling names the shape.
  ["mtl", E("mtl", "Montréal (Census metropolitan area, Quebec). GDP per person ($): 63,925 (2022). Source: 36-10-0468-01 / 17-10-0148-01. Note: GDP published on 2011-vintage CMA definition; population on 2021 boundaries (2022 population differs by -0.15% between 2016 and 2021 boundaries)", { title: "Montréal (Census metropolitan area, Quebec) — GDP per person ($)" })],
  ["tor", E("tor", "Toronto (Census metropolitan area, Ontario). GDP per person ($): 79,249 (2022). Source: 36-10-0468-01 / 17-10-0148-01. Note: GDP published on 2011-vintage CMA definition; population on 2021 boundaries (2022 population differs by -1.41% between 2016 and 2021 boundaries)", { title: "Toronto (Census metropolitan area, Ontario) — GDP per person ($)" })],
  ["mtlf", E("mtlf", `Montréal (Région métropolitaine de recensement, Québec). PIB par habitant ($)${NB}: 63${NB}925 (2022). Source${NB}: 36-10-0468-01 / 17-10-0148-01.`, { lang: "fr", title: "Montréal (Région métropolitaine de recensement, Québec) — PIB par habitant ($)" })],
  ["torf", E("torf", `Toronto (Région métropolitaine de recensement, Ontario). PIB par habitant ($)${NB}: 79${NB}249 (2022). Source${NB}: 36-10-0468-01 / 17-10-0148-01.`, { lang: "fr", title: "Toronto (Région métropolitaine de recensement, Ontario) — PIB par habitant ($)" })],
  ["chsj", E("chsj", "St. John's (Census metropolitan area, Newfoundland and Labrador). Innovation chain. Stage percentiles (0–100, median 50): Science: 75; Patents & IP: 23; Startups: 46; Scale-up & capital: 96. Diagnosis: Science ahead of startups.", { measure: "chain", title: "St. John's (Census metropolitan area, Newfoundland and Labrador) — Innovation chain" })],
  ["chsjf", E("chsjf", `St. John's (Région métropolitaine de recensement, Terre-Neuve-et-Labrador). Chaîne d'innovation. Centiles par étape (0 à 100, médiane 50)${NB}: Science${NB}: 75; Brevets et PI${NB}: 23; Jeunes pousses${NB}: 46; Expansion et capital${NB}: 96. Diagnostic${NB}: La science devance les jeunes pousses.`, { lang: "fr", measure: "chain", title: "St. John's (Région métropolitaine de recensement, Terre-Neuve-et-Labrador) — Chaîne d'innovation" })],
  ["t10", E("t10", "St. John's (Census metropolitan area, Newfoundland and Labrador). Share in global top 10% cited (%): 18.2 (2021-2025). Source: OpenAlex distinct works (openalex_cma.py). Note: share of distinct works in the global top 10% cited", { title: "St. John's (Census metropolitan area, Newfoundland and Labrador) — Share in global top 10% cited (%)" })],
  ["stem", E("stem", "St. John's (Census metropolitan area, Newfoundland and Labrador). Workers in STEM occupations (%): 6.8 (2021). Source: 98-10-0454-01. Note: people in STEM occupations (NOC 2021 category A) as a share of all occupations, 2021 Census (25% sample)", { title: "St. John's (Census metropolitan area, Newfoundland and Labrador) — Workers in STEM occupations (%)" })],
  ["gsj", E("gsj", "St. John's (Census metropolitan area, Newfoundland and Labrador). GDP ($ millions): 14,573 (2022). Source: 36-10-0468-01. Note: GDP published on 2011-vintage CMA definition; population on 2021 boundaries (2022 population differs by 2.55% between 2016 and 2021 boundaries)", { title: "St. John's (Census metropolitan area, Newfoundland and Labrador) — GDP ($ millions)" })],
  ["sw", E("sw", "St. John's (Census metropolitan area, Newfoundland and Labrador). Research works per 100k (2021–25): 5,732 (2021-2025). Source: OpenAlex distinct works (openalex_cma.py). Note: per 100k mean 2021-2025 population (N6)", { title: "St. John's (Census metropolitan area, Newfoundland and Labrador) — Research works per 100k (2021–25)" })],
  ["bl", E("bl", "St. John's (Census metropolitan area, Newfoundland and Labrador). Employer business locations per 1,000: 32.5 (2026-06 / pop 2025). Source: 33-10-1176-01 / 17-10-0148-01. Note: employer business LOCATIONS, not firms; population year 2025 (latest)", { title: "St. John's (Census metropolitan area, Newfoundland and Labrador) — Employer business locations per 1,000" })],
  ["sred", E("sred", "We enhanced and simplified the Scientific Research and Experimental Development (SR&ED) tax incentive program by expanding access to the enhanced credit, restoring support for capital expenditures, and increasing the annual eligible expenditure limit on which the enhanced credit can be earned to $6 million to help businesses innovate and grow.", { kind: "policy", status: null, region: null, level: null, title: "Budget 2026, chapter 1" })],
  ["sjs", E("sjs", "Saint John-St. Stephen (Economic region, Testland). GDP per person ($): 64,853 (2022).", { level: "er" })],
  ["pmm", E("pmm", "Rainfall of 5 mm was recorded over the period.", { kind: "method", status: null, region: null, level: null })],
  // fix round 5 fixtures (real text from data/processed/chat/corpus.jsonl)
  ["nl", E("nl", "Newfoundland and Labrador. Venture capital ($ millions): 21 (YTD Q3 2026). Source: CVCA heat map.", { level: "pr", title: "Newfoundland and Labrador — Venture capital ($ millions)" })],
  ["nlf", E("nlf", `Terre-Neuve-et-Labrador. Capital de risque (millions $)${NB}: 21 (cumul au T3 2026). Source${NB}: CVCA heat map.`, { lang: "fr", level: "pr", title: "Terre-Neuve-et-Labrador — Capital de risque (millions $)" })],
  ["nld", E("nld", "Newfoundland and Labrador. Venture capital deals: 3 (YTD Q3 2026). Source: CVCA heat map.", { level: "pr", title: "Newfoundland and Labrador — Venture capital deals" })],
  ["hch", E("hch", "Halifax (Census metropolitan area, Nova Scotia). Innovation chain. Stage percentiles (0–100, median 50): Science: 79; Patents & IP: 52; Startups: 55; Scale-up & capital: 70. Diagnosis: Science ahead of startups.", { measure: "chain", title: "Halifax (Census metropolitan area, Nova Scotia) — Innovation chain" })],
  ["tch", E("tch", "Toronto (Census metropolitan area, Ontario). Innovation chain. Stage percentiles (0–100, median 50): Science: 47; Patents & IP: 70; Startups: 94; Scale-up & capital: 87. Diagnosis: Growth ahead of research.", { measure: "chain", title: "Toronto (Census metropolitan area, Ontario) — Innovation chain" })],
  ["hpat", E("hpat", "Halifax (Census metropolitan area, Nova Scotia). Patents per 100k: 8.4 (2017-2021). Source: CIPO patent data 2024-10-11. Note: CIPO applications filed 2017-2021, fractional by inventor, placed by inventor postal code (population-weighted FSA, F10); annual mean; per 100k, population 2021", { title: "Halifax (Census metropolitan area, Nova Scotia) — Patents per 100k" })],
  ["hxp", E("hxp", "Halifax (Census metropolitan area, Nova Scotia). Population: 544,834 (2025). Source: 17-10-0148-01.", { title: "Halifax (Census metropolitan area, Nova Scotia) — Population" })],
  ["mchain", E("mchain", "Each stage gets a 0–100 score: its place among peers (the census metropolitan areas, or the economic regions). 50 is the middle. Strong: above 60. Break: a drop of 20 or more after a stage above 50.", { kind: "method", status: null, region: null, level: null, title: "Field guide › 1 · The chain" })],
  ["pol1", E("pol1", "Canada's Early and Growth Stage Investment Strategy, first announced in Budget 2025, addresses persistent financing gaps facing Canada's most promising firms. Through up to $750 million in investments, offered on a cash basis, the Strategy will mobilise domestic private capital and help Canadian companies grow and scale right here in Canada.", { kind: "policy", status: null, region: null, level: null, vintage: "2026-11-05", title: "Chapter 1: Canada's Investment Supercycle › Helping Canadian innovators scale at home … Boosting innovation and commercialisation" })],
  // final fix fixtures (real text from data/processed/chat/corpus.jsonl): a = St. John's, b = Grand Falls-Windsor patents.
  ["pa", E("pa", `St. John's (Census metropolitan area, Newfoundland and Labrador). Patents per 100k: 5.5 (2017-2021). Source: CIPO patent data 2024-10-11. Note: CIPO applications filed 2017-2021, fractional by inventor, placed by inventor postal code (population-weighted FSA, F10); annual mean; per 100k, population 2021`, { title: `St. John's (Census metropolitan area, Newfoundland and Labrador) — Patents per 100k`, vintage: "2017-2021", measure: "patents_per_100k" })],
  ["pb", E("pb", `Grand Falls-Windsor (Census agglomeration, Newfoundland and Labrador). Patents per 100k: 3.0 (2017-2021). Source: CIPO patent data 2024-10-11. Note: CIPO applications filed 2017-2021, fractional by inventor, placed by inventor postal code (population-weighted FSA, F10); annual mean; per 100k, population 2021`, { title: `Grand Falls-Windsor (Census agglomeration, Newfoundland and Labrador) — Patents per 100k`, vintage: "2017-2021", measure: "patents_per_100k" })],
  ["fpa", E("fpa", `St. John's (Région métropolitaine de recensement, Terre-Neuve-et-Labrador). Brevets pour 100 000 hab.${NB}: 5,5 (2017-2021). Source${NB}: CIPO patent data 2024-10-11. Note (en anglais)${NB}: CIPO applications filed 2017-2021, fractional by inventor, placed by inventor postal code (population-weighted FSA, F10); annual mean; per 100k, population 2021`, { lang: "fr", title: `St. John's (Région métropolitaine de recensement, Terre-Neuve-et-Labrador) — Brevets pour 100 000 hab.`, vintage: "2017-2021", measure: "patents_per_100k" })],
  ["fpb", E("fpb", `Grand Falls-Windsor (Agglomération de recensement, Terre-Neuve-et-Labrador). Brevets pour 100 000 hab.${NB}: 3,0 (2017-2021). Source${NB}: CIPO patent data 2024-10-11. Note (en anglais)${NB}: CIPO applications filed 2017-2021, fractional by inventor, placed by inventor postal code (population-weighted FSA, F10); annual mean; per 100k, population 2021`, { lang: "fr", title: `Grand Falls-Windsor (Agglomération de recensement, Terre-Neuve-et-Labrador) — Brevets pour 100 000 hab.`, vintage: "2017-2021", measure: "patents_per_100k" })],
  ["fed", E("fed", `St. John's (Census metropolitan area, Newfoundland and Labrador). Federal innovation funding per person ($/yr): 47 (fiscal 2021-22 to 2024-25). Source: Proactive Disclosure G&C (commitments). Note: NRC-IRAP + Strategic Innovation Fund + Global Innovation Clusters; committed dollars (Proactive Disclosure, latest amendment), annual mean, per person, population 2025`, { title: `St. John's (Census metropolitan area, Newfoundland and Labrador) — Federal innovation funding per person ($/yr)`, vintage: "fiscal 2021-22 to 2024-25", measure: "federal_reach" })],
  ["gdp", E("gdp", `St. John's (Census metropolitan area, Newfoundland and Labrador). GDP per person ($): 64,853 (2022). Source: 36-10-0468-01 / 17-10-0148-01. Note: GDP published on 2011-vintage CMA definition; population on 2021 boundaries (2022 population differs by 2.55% between 2016 and 2021 boundaries)`, { title: `St. John's (Census metropolitan area, Newfoundland and Labrador) — GDP per person ($)`, vintage: "2022", measure: "gdp_per_capita" })],
  ["blf", E("blf", `St. John's (Région métropolitaine de recensement, Terre-Neuve-et-Labrador). Établissements employeurs pour 1 000 hab.${NB}: 32,5 (2026-06 / pop. 2025). Source${NB}: 33-10-1176-01 / 17-10-0148-01. Note (en anglais)${NB}: employer business LOCATIONS, not firms; population year 2025 (latest)`, { lang: "fr", title: `St. John's (Région métropolitaine de recensement, Terre-Neuve-et-Labrador) — Établissements employeurs pour 1 000 hab.`, vintage: "2026-06 / pop 2025", measure: "business_locations_per_1k" })],
  ["rch", E("rch", `St. John's (Census metropolitan area, Newfoundland and Labrador). Research chairs per 100k: 7.8 (2024-25). Source: NSERC / SSHRC / CIHR award files. Note: Canada Research Chairs and Canada Excellence Research Chairs paid in fiscal 2024-25, by host institution; per 100k, population 2025`, { title: `St. John's (Census metropolitan area, Newfoundland and Labrador) — Research chairs per 100k`, vintage: "2024-25", measure: "research_chairs_per_100k" })],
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
  // Changed by fix1 C2: a scale word on the answer side needs the entry to carry that scale word.
  it("matches a scale word only when the entry text carries it", () => {
    const [x] = extractNumbers("64,853 million", "en"); const [y] = extractNumbers("64,853", "en");
    expect(sameNumber(x!, y!)).toBe(false);
    expect(sameNumber(x!, y!, "GDP ($ millions): 64,853")).toBe(true);
    expect(sameNumber(y!, x!)).toBe(true);
  });
  it("keeps signs and decimal places", () => {
    expect(extractNumbers("-1.9 and −2.4 and 2021-2025", "en").map((n) => n.base)).toEqual([-1.9, -2.4, 2021, 2025]);
    const [a] = extractNumbers("3.0", "en"); const [b] = extractNumbers("3", "en");
    expect(sameNumber(a!, b!)).toBe(false);
  });
  it("masks periods, denominators, sections and legends but keeps the year", () => {
    expect(extractNumbers("32.5 (2026-06-15) per 1,000 pop., pour 1 000 hab., / 100k, §5.6", "en").map((n) => n.base)).toEqual([32.5, 2026]);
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

describe("fix1 C1: structured fragments are literal tokens", () => {
  it("fails a month read as a value", () => bad("Testville has 6 employer establishments per 1,000 [s].", 2));
  it("fails a denominator read as a value", () => bad("Testville has 1,000 employer establishments [s].", 2));
  it("fails a section number read as a figure", () => bad("GDP grew 5.6% [sec].", 2));
  it("fails the chain legend median read as a score", () => bad("Testville's patents score is 50 [ch].", 2));
  it("passes the real score", () => ok("Testville's patents score is 41 [ch]."));
  it("passes the legend quoted as written", () => ok("Stage percentiles (0–100, median 50): Patents 41 [ch]."));
  it("passes a denominator and period quoted as written", () =>
    ok("Testville has 32.5 employer establishments per 1,000 pop. in 2026-06 [s]."));
  it("fails a denominator not in the entry", () => bad("Testville has 32.5 employer establishments per 100 pop. [s].", 2));
  it("passes the FR denominator", () => ok("Testville compte 32,5 établissements pour 1 000 habitants [r].", "fr"));
});

describe("fix1 C2: scale words must agree", () => {
  it("fails billions against millions", () => bad("Testville's GDP was $9,719 billion in 2022 [gm].", 2));
  it("fails a scale the entry does not carry", () => bad("Testville's GDP per person was $64,853 million in 2022 [a].", 2));
  it("passes the entry's own scale", () => ok("Testville's GDP was $9,719 million in 2022 [gm]."));
  it("passes the bare number", () => ok("Testville's GDP was 9,719 in 2022 [gm]."));
  it("keeps conversions rejected", () => bad("The fund provides $1.2 million [pm].", 2));
});

describe("fix1 C3: signs count", () => {
  it("fails dropping a minus", () => bad("Testville's growth rate was 1.9 in 2022 [k].", 2));
  it("fails dropping a true minus sign", () => bad("Exampleton's growth rate was 2.4 in 2022 [k2].", 2));
  it("passes the signed value", () => ok("Testville's growth rate was -1.9 in 2022 [k]."));
  it("passes the true minus sign", () => ok("Exampleton's growth rate was −2.4 in 2022 [k2]."));
});

describe("fix1 C4: every numeral is checked", () => {
  it("fails 'two thousand'", () => bad("Testville has two thousand research works per 100k [d].", 2));
  it("fails 'a quarter'", () => bad("A quarter of Testville's research works per 100k [d].", 2));
  it("fails 'half'", () => bad("Testville has half the research works per 100k [d].", 2));
  it("fails 'twice'", () => bad("Testville has twice as many research works per 100k [d].", 2));
  it("fails full-width digits", () => bad("Testville's GDP per person was $９９９ [a].", 2));
  it("fails Arabic-Indic digits", () => bad("Testville's GDP per person was ٩٩٩ [a].", 2));
  it("fails a Roman numeral year", () => bad("Testville's GDP per person was $64,853 in MMXXII [a].", 2));
  it("fails digits glued to letters", () => bad("Testville's GDP per person was CAD99,999 [a].", 2));
  it("fails digits glued to a colon", () => bad("Testville's GDP per person: GDP:99,999 [a].", 2));
  it("fails Q3", () => bad("Testville's GDP per person in Q3 2022 was $64,853 [a].", 2));
  it("fails FR number words", () => bad("Testville compte deux universités [r].", 2, "fr"));
  it("passes a number word the entry itself uses", () => ok("The fund provides $1.2 billion over five years starting in 2028-29 [p]."));
});

describe("fix1 C5: N/A is never a value", () => {
  it("fails 'no' on an N/A card", () => bad("Testville recorded no venture capital [v].", 4));
  it("fails FR 'pas de'", () => bad("Testville n'a pas de capital de risque [v].", 4, "fr"));
  it("fails a number on an N/A card", () => bad("Testville had 100 venture capital deals per 100k [v].", 2));
  it("fails 0 on an N/A card co-cited with a valued card", () => bad("Testville had 0 venture capital per 100k [v][d].", 2));
  it("passes saying it is not available", () => ok("Venture capital data are not available for Testville [v]."));
  it("passes 'no data'", () => ok("No data are available for Testville [v]."));
});

describe("fix1 C6: uncited text", () => {
  it("fails an uncited claim", () => bad("Testville is the richest city in Canada.", 1));
  it("fails an uncited superlative after the citation", () =>
    bad("Testville's GDP per person was $64,853 in 2022 [a]. That is the highest in Canada.", 1));
  it("fails an uncited count", () => bad("Testville has two universities.", 1));
  it("fails a long uncited sentence between citations", () =>
    bad("Testville's GDP per person was $64,853 in 2022 [a]. It is also very notable overall. Exampleton's was ≈ 51,200 [b].", 1));
  it("passes a short connective between citations", () =>
    // Changed by final review A2: the second figure keeps its denominator ("per person").
    ok("Testville's GDP per person was $64,853 in 2022 [a]. Also, Exampleton's GDP per person was ≈ 51,200 [b]."));
  it("runs rule 5 on framing", () => bad("This is the best place. Testville's GDP per person was $64,853 [a].", 5));
});

describe("fix1 I1: what the cited card itself states", () => {
  it("passes 'top 10%' when the card says it", () => ok("The share in the global top 10% was 18.2 [x]."));
  it("fails 'top' when the card does not say it", () => bad("Testville has the top GDP per person, $64,853 [a].", 5));
  // Changed by fix3 R3-E2: the card's subject word ("science") must be in the answer sentence.
  it("passes a chain diagnosis present in the card", () => ok("Science is ahead of startups [ch]."));
  it("passes 'most recent'", () => ok("The most recent data (2025) show 243,478 people [u]."));
  it("passes 'first nine months' style phrases", () => ok("In the first nine months of 2025, Testville had 243,478 people [u]."));
});

describe("fix1 I2: comparatives", () => {
  it("fails the wrong direction", () => bad("Testville's 1,234.5 works per 100k is lower than Exampleton's 980.2 [d][g].", 5));
  it("fails a comparison with no values", () => bad("Testville exceeds Exampleton [d][g].", 5));
  it("fails a ratio word", () => bad("Testville has twice the 1,234.5 of Exampleton's 980.2 [d][g].", 5));
  it("passes the right direction", () => ok("Testville's 1,234.5 works per 100k is higher than Exampleton's 980.2 [d][g]."));
  it("passes a lesser word with the right direction", () => ok("Exampleton's 980.2 works per 100k is lower than Testville's 1,234.5 [d][g]."));
  it("fails two values from one entry", () => bad("Testville's 1,234.5 is higher than its 1,234.5 [d].", 5));
});

describe("fix1 I3: estimates", () => {
  it("fails 'official'", () => bad("Exampleton's official GDP per person was ≈ 51,200 [b].", 3));
  it("fails FR 'réel'", () => bad("Le PIB réel d'Exampleton était ≈ 51 200 [b].", 3, "fr"));
});

describe("fix1 M1: no added precision", () => {
  it("fails 3.0 against 3", () => bad("Testville's score was 3.0 in 2022 [w].", 2));
  it("fails 64,853.00 against 64,853", () => bad("Testville's GDP per person was $64,853.00 in 2022 [a].", 2));
  it("passes 3", () => ok("Testville's score was 3 in 2022 [w]."));
});

describe("fix2 R2-C1: scale tokens", () => {
  it("fails trillions against millions", () => bad("Testville's GDP was $9,719 trillion in 2022 [gm].", 2));
  it("fails bn glued", () => bad("Testville's GDP was $9,719bn in 2022 [gm].", 2));
  it("fails bn spaced", () => bad("Testville's GDP was $9,719 bn in 2022 [gm].", 2));
  it("fails FR Md$", () => bad("Le PIB de Testville était de 9 719 Md$ en 2022 [gm].", 2, "fr"));
  it("fails a glued unknown letter run", () => bad("Testville's GDP was $9,719xyz in 2022 [gm].", 2));
  it("passes M", () => ok("Testville's GDP was $9,719M in 2022 [gm]."));
  it("passes mn", () => ok("Testville's GDP was $9,719 mn in 2022 [gm]."));
  it("reads every spelling", () => {
    const v = (t: string) => extractNumbers(t, "en", { answer: true })[0]?.value;
    expect([v("1 k"), v("1K"), v("1 mille"), v("1M$"), v("1 mn"), v("1 Md"), v("1 Mds"), v("1 Md$"), v("1 G$"), v("1 bn"), v("1B"), v("1 trillion"), v("1 tn"), v("1 T$")])
      .toEqual([1e3, 1e3, 1e3, 1e6, 1e6, 1e9, 1e9, 1e9, 1e9, 1e9, 1e9, 1e12, 1e12, 1e12]);
  });
});

describe("fix2 R2-C2: signs", () => {
  it("fails an en dash minus", () => bad("Testville's score was –3 in 2022 [w].", 2));
  // Changed by fix3 R3-C4: a dash followed by a space is never a sign.
  it("does not read a spaced hyphen as a minus", () => ok("Testville's score was - 3 in 2022 [w]."));
  it("fails 'minus 3'", () => bad("Testville's score was minus 3 in 2022 [w].", 2));
  it("fails 'negative 3'", () => bad("Testville's score was negative 3 in 2022 [w].", 2));
  it("passes an en dash for a true minus", () => ok("Exampleton's growth rate was –2.4 in 2022 [k2]."));
  it("keeps ranges", () => {
    expect(extractNumbers("10–12 and 2021 - 2025 and 2021-2025", "en", { answer: true }).map((n) => n.base)).toEqual([10, 12, 2021, 2025, 2021, 2025]);
  });
  it("does not read French moins as a sign", () => expect(extractNumbers("moins de 5", "fr", { answer: true })[0]?.base).toBe(5));
});

describe("fix2 R2-C3: other numerals", () => {
  it("fails a vulgar fraction", () => bad("Testville's score was ½ in 2022 [w].", 2));
  it("fails a circled digit", () => bad("Testville's score was ③ in 2022 [w].", 2));
  it("fails a Roman numeral character", () => bad("Testville's score was Ⅲ in 2022 [w].", 2));
  it("fails a superscript", () => bad("Testville's score was 3³ in 2022 [w].", 2));
});

describe("fix2 R2-I1: years are not denominators", () => {
  it("passes a French sentence opening with Pour 2025", () => ok(`Pour 2025, la population de Testville était de 243${NB}478 [pf].`, "fr"));
  it("passes 'for 2025'", () => ok("For 2025, Testville had 243,478 people [u]."));
  it("still masks a power-of-ten denominator", () => bad("Testville has 1,000 employer establishments [s].", 2));
});

describe("fix2 R2-I2: chain cards give their stage values even when N/A", () => {
  it("passes a stage value next to an unavailable stage", () => ok("Testville: Science 80; startups are not available [chn]."));
  it("fails an invented stage value", () => bad("Testville: Startups 55 [chn].", 2));
});

describe("fix2 R2-I3: framing is one sentence", () => {
  it("fails a second uncited sentence", () =>
    bad("Testville hosts the national space agency. It also has a major university. GDP was $64,853 [a].", 1));
});

describe("fix2 R2-I4: ordinals are ranks", () => {
  it("fails 'fourth'", () => bad("Testville is fourth in Canada [a].", 5));
  it("fails FR 'quatrième'", () => bad("Testville est quatrième au Canada [f].", 5, "fr"));
  it("fails '2nd'", () => bad("Testville is 2nd in Canada [a].", 5));
});

describe("fix2 R2-I5: card-stated phrases only", () => {
  it("fails 'lower' that only appears in a place name", () =>
    bad("Lower Mainland-Southwest has 12.2 works per 100k, which is lower than Testville's 5.5 [lm][sj].", 5));
  it("fails 'top city'", () => bad("Testville is the top city for science [x].", 5));
  it("fails 'first for'", () => bad("Testville was first for business openings [or].", 5));
  it("passes 'top 10%' with the % label", () => ok("The share in the global top 10% was 18.2% [x]."));
  // Changed by fix5 R5-4: in the card the phrase follows "(" (an empty subject), which never exempts.
  it("fails 'first-time entrants' from the note (empty subject)", () => bad("Testville's first-time entrants are not published for CMAs [or].", 5));
  it("passes the real opening rate", () => ok("Testville had 50.6 business openings per 100 active (12 months) [or]."));
});

describe("fix2 R2-I6: French comparatives", () => {
  it("passes plus élevé que", () =>
    ok("Le PIB par habitant de Testville (64 853 $) est plus élevé que celui d'Exampleton (≈ 51 200 $) [f][b].", "fr"));
  it("passes plus bas que", () =>
    ok("Le PIB par habitant d'Exampleton (≈ 51 200 $) est plus bas que celui de Testville (64 853 $) [b][f].", "fr"));
  it("fails the wrong direction", () =>
    bad("Le PIB par habitant de Testville (64 853 $) est plus bas que celui d'Exampleton (≈ 51 200 $) [f][b].", 5, "fr"));
  it("keeps the article form as a superlative", () => bad("Testville a le PIB le plus élevé, 64 853 $ [f].", 5, "fr"));
});

describe("fix2 R2-I7: quarters and FR grouping", () => {
  it("passes EN YTD Q3", () => ok("Venture capital was $21 million (YTD Q3 2026) [vc]."));
  it("passes FR cumul au T3", () => ok("Le capital de risque était de 21 millions $ (cumul au T3 2026) [vc].", "fr"));
  it("fails another quarter", () => bad("Venture capital was $21 million (YTD Q4 2026) [vc].", 2));
  it("does not join a group with a year", () => {
    expect(extractNumbers("21 2026 et 243 478 2025", "fr", { answer: true }).map((n) => n.base)).toEqual([21, 2026, 243478, 2025]);
  });
});

describe("fix2 R2-I8: years in comparisons", () => {
  it("passes a year beside two compared values", () =>
    // Changed by final review A2: the compared figures keep their denominator.
    ok("In 2022, Testville's GDP per person ($64,853) was higher than Exampleton's (≈ 51,200) [a][b]."));
  it("fails a year as a compared value", () =>
    bad("Exampleton's ≈ 51,200 was higher than Testville's 2022 figure [a][b].", 5));
});

describe("fix2 minors", () => {
  it("R2-M2 accepts aucune donnée", () => ok("Aucune donnée n'est disponible pour Testville [c].", "fr"));
  it("R2-M2 reads pour cent as percent", () => ok("La part de Testville était de 18,2 pour cent [x].", "fr"));
  it("R2-M3 fails % on a value that has no % unit", () => bad("Testville's score was 3% in 2022 [w].", 2));
  it("R2-M4 fails a scale word that is not the number's own in a policy", () => bad("The fund is $2 million [pol].", 2));
  it("R2-M4 passes the number's own scale", () => ok("The fund is $5 million over three years [pol]."));
  // live evaluation 2026-12-06: a Budget table row quoted without its column headings or units
  it("fails numbers found only in a policy table row", () => bad("Le Budget prévoit au CNRC 65, 107, 126 et 298 pour cette initiative [tab].", 2));
  it("passes a number from the prose of the same policy entry", () => ok("The initiative received 40 projects in its first round [tab]."));
});

describe("fix3 R3-S1/S2: uncited text", () => {
  it("fails a trailing 'It doubled.'", () => bad("Testville's GDP per person was $64,853 in 2022 [a]. It doubled.", 1));
  it("fails a trailing FR 'Il a doublé.'", () => bad("Le PIB par habitant de Testville était de 64 853 $ en 2022 [f]. Il a doublé.", 1, "fr"));
  it("fails a trailing 'It is higher.'", () => bad("Testville's GDP per person was $64,853 in 2022 [a]. It is higher.", 1));
  it("fails a trailing 'Growth was strong.'", () => bad("Testville's GDP per person was $64,853 in 2022 [a]. Growth was strong.", 1));
  it("fails a comparative in the framing sentence", () =>
    bad("Testville's economy is larger than Exampleton's. Its GDP per person was $64,853 [a].", 5));
  it("fails a ratio word in the framing sentence", () =>
    bad("Testville has twice the economy of Exampleton. Its GDP per person was $64,853 [a].", 5));
});

describe("fix3 R3-S3: place names are not claims", () => {
  it("passes a place name containing 'Lower'", () => ok("Lower Mainland-Southwest had 3,130 research works per 100k (2021-2025) [lm3]."));
  it("still fails the wrong direction", () =>
    bad("Lower Mainland-Southwest has 12.2 works per 100k, which is lower than Testville's 5.5 [lm][sj].", 5));
});

describe("fix3 R3-C1/C2/C3: scale and unit tokens", () => {
  it("fails NBSP before bn", () => bad(`Testville's GDP was $9,719${NB}bn in 2022 [gm].`, 2));
  it("fails narrow NBSP before Md$", () => bad(`Le PIB de Testville était de 9${NN}719${NN}Md$ en 2022 [gm].`, 2, "fr"));
  it("fails B", () => bad("Testville's GDP was $9,719 B in 2022 [gm].", 2));
  it("fails G$", () => bad("Le PIB de Testville était de 9 719 G$ en 2022 [gm].", 2, "fr"));
  it("fails a hyphenated billion", () => bad("Testville's GDP was a $9,719-billion figure in 2022 [gm].", 2));
  it("passes a hyphenated million", () => ok("Testville's GDP was a $9,719-million figure in 2022 [gm]."));
  it("fails an unknown T", () => bad("Testville's GDP was $9,719 T in 2022 [gm].", 2));
  it("fails an unknown 'bil.'", () => bad("Testville's GDP was $9,719 bil. in 2022 [gm].", 2));
  it("fails an unknown MM", () => bad("Testville's GDP per person was $64,853 MM in 2022 [a].", 2));
  it("passes hab.", () => ok("Testville compte 32,5 établissements pour 1 000 hab. [r].", "fr"));
  it("fails 'a trillion'", () => bad("Testville has nearly a trillion dollars in GDP per person [gm].", 2));
  it("fails FR 'un billion'", () => bad("Testville a un billion de dollars [gmf].", 2, "fr"));
  it("reads FR billions as 10^12", () => {
    expect(extractNumbers("9 719 billions", "fr", { answer: true })[0]?.value).toBe(9719e12);
    expect(extractNumbers("9,719 billion", "en", { answer: true })[0]?.value).toBe(9719e9);
  });
});

describe("fix3 R3-C4: dashes", () => {
  it("fails a true minus before a currency symbol", () => bad("Venture capital was −$21 million [vc].", 2));
  it("fails a hyphen minus before a currency symbol", () => bad("Venture capital was -$21 million [vc].", 2));
  it("fails 'negative $21 million'", () => bad("Venture capital was negative $21 million [vc].", 2));
  it("passes em-dash asides", () => ok("Testville — 243,478 in 2025 — is the population [u]."));
  it("passes a Markdown bullet", () => ok("- 2025: 243,478 [u]."));
  it("passes a spaced hyphen after a place", () => ok("Testville - 243,478 in 2025 [u]."));
});

describe("fix3 R3-C5: ratio verbs are computed claims", () => {
  it("fails 'doubled'", () => bad("Testville's GDP per person doubled to $64,853 [a].", 2));
  it("fails FR 'a doublé'", () => bad("Le PIB par habitant de Testville a doublé pour atteindre 64 853 $ [f].", 2, "fr"));
  it("fails 'tenfold'", () => bad("Testville's GDP per person rose tenfold to $64,853 [a].", 2));
  it("fails 'multiplied by'", () => bad("Testville's GDP per person was multiplied by 3 to $64,853 [a].", 2));
});

describe("fix3 R3-E1/E2: exemptions", () => {
  it("fails 'first' with no next word", () => bad("In business openings, Testville was first [or].", 5));
  it("fails 'first,' with a comma", () => bad("Testville was first, with 50.6 openings per 100 active [or].", 5));
  it("fails 'on top'", () => bad("Testville came out on top [x].", 5));
  it("fails a card phrase without its subject", () => bad("Patents & IP (23) are ahead of startups (46) [ch].", 5));
  it("fails 'top 10%' without 'global'", () => bad("Testville is in the top 10% of Canadian cities [x].", 5));
  it("passes the global top 10%", () => ok("The share in the global top 10% was 18.2% [x]."));
});

describe("fix3 R3-U1/U2/U3/U4: units, denominators, quarters, abbreviations", () => {
  it("passes % of GDP", () => ok("Testville's R&D spending was 1.3% of GDP in 2023 [gerd]."));
  it("passes FR % du PIB", () => ok(`Les dépenses de Testville étaient de 1,3${NB}% du PIB en 2023 [gerdf].`, "fr"));
  it("fails another denominator unit", () => bad("Testville had 50.6 openings per 100 people [or].", 2));
  it("fails workers on a no-unit denominator", () => bad("Testville had 5.5 patents per 100,000 workers [pat].", 2));
  it("passes the same unit class", () => ok("Testville had 50.6 openings per 100 active (12 months) [or]."));
  it("passes a slash denominator without spaces", () => ok("Testville has 32.5/1,000 employer establishments [s]."));
  it("passes 'year to date (Q3 2026)'", () => ok("Venture capital was $21 million year to date (Q3 2026) [vc]."));
  it("passes 'through Q3 2026'", () => ok("Venture capital was $21 million through Q3 2026 [vc]."));
  it("fails Q2 2026", () => bad("Venture capital was $21 million (Q2 2026) [vc].", 2));
  it("fails Q3 2025", () => bad("Venture capital was $21 million (Q3 2025) [vc].", 2));
  // Changed by final review C2: the place named must be the cited card's place, so the fixture is that place.
  it("does not split after St. following a hyphen", () => ok("Saint John-St. Stephen's GDP per person was $64,853 in 2022 [sjs]."));
});

describe("fix4 R4-1: comparatives by stem, with direction", () => {
  const wrong = [
    "Montréal's GDP per person ($63,925) exceeded Toronto's ($79,249) [mtl][tor].",
    "Montréal's GDP per person ($63,925) outpaced Toronto's ($79,249) [mtl][tor].",
    "Montréal's GDP per person ($63,925) outperforms Toronto's ($79,249) [mtl][tor].",
    "Montréal's GDP per person ($63,925) surpassed Toronto's ($79,249) [mtl][tor].",
    "Montréal's GDP per person ($63,925) beat Toronto's ($79,249) [mtl][tor].",
    "Montréal's GDP per person ($63,925) tops Toronto's ($79,249) [mtl][tor].",
    "Montréal's GDP per person ($63,925) is richer than Toronto's ($79,249) [mtl][tor].",
    "Montréal's GDP per person ($63,925) outstripped Toronto's ($79,249) [mtl][tor].",
    "Montréal's GDP per person ($63,925) overtook Toronto's ($79,249) [mtl][tor].",
    "Montréal's GDP per person ($63,925) dwarfs Toronto's ($79,249) [mtl][tor].",
    "Montréal's GDP per person ($63,925) eclipsed Toronto's ($79,249) [mtl][tor].",
    "Montréal's GDP per person ($63,925) led Toronto's ($79,249) [mtl][tor].",
    "Montréal's GDP per person ($63,925) is bigger than Toronto's ($79,249) [mtl][tor].",
    "Toronto's GDP per person ($79,249) lagged Montréal's ($63,925) [tor][mtl].",
    "Toronto's GDP per person ($79,249) trailed Montréal's ($63,925) [tor][mtl].",
    "Toronto's GDP per person ($79,249) lags behind Montréal's ($63,925) [tor][mtl].",
    "Toronto's GDP per person ($79,249) is poorer than Montréal's ($63,925) [tor][mtl].",
  ];
  for (const a of wrong) it(`fails: ${a.slice(25, 70)}`, () => bad(a, 5));
  it("fails FR dépassait in the wrong direction", () =>
    bad("Le PIB par habitant de Montréal (63 925 $) dépassait celui de Toronto (79 249 $) [mtlf][torf].", 5, "fr"));
  it("fails FR devancent in the wrong direction", () =>
    bad("Montréal et ses banlieues (63 925 $) devancent Toronto (79 249 $) [mtlf][torf].", 5, "fr"));
  it("fails FR surpasse in the wrong direction", () => bad("Montréal (63 925 $) surpasse Toronto (79 249 $) [mtlf][torf].", 5, "fr"));
  it("fails FR excède in the wrong direction", () => bad("Montréal (63 925 $) excède Toronto (79 249 $) [mtlf][torf].", 5, "fr"));
  it("fails FR est à la traîne in the wrong direction", () => bad("Toronto (79 249 $) est à la traîne de Montréal (63 925 $) [torf][mtlf].", 5, "fr"));
  it("fails an unknown-direction '-er than' even with the values in order", () =>
    bad("Toronto's GDP per person ($79,249) is healthier than Montréal's ($63,925) [tor][mtl].", 5));
  it("fails a comparative stem with one value", () => bad("Toronto's GDP per person ($79,249) outpaced Montréal's [tor][mtl].", 5));
  const right = [
    "Toronto's GDP per person ($79,249) exceeded Montréal's ($63,925) [tor][mtl].",
    "Toronto's GDP per person ($79,249) outpaced Montréal's ($63,925) [tor][mtl].",
    "Toronto's GDP per person ($79,249) is richer than Montréal's ($63,925) [tor][mtl].",
    "Montréal's GDP per person ($63,925) trailed Toronto's ($79,249) [mtl][tor].",
    "Montréal's GDP per person ($63,925) lagged Toronto's ($79,249) [mtl][tor].",
  ];
  for (const a of right) it(`passes: ${a.slice(25, 70)}`, () => ok(a));
  it("passes FR dépassait in the right direction", () =>
    ok("Le PIB par habitant de Toronto (79 249 $) dépassait celui de Montréal (63 925 $) [torf][mtlf].", "fr"));
  // Changed by final review A2: "par habitant" stays with the figures.
  it("passes FR devance in the right direction", () => ok("Le PIB par habitant de Toronto (79 249 $) devance celui de Montréal (63 925 $) [torf][mtlf].", "fr"));
  it("does not treat 'other than' as a comparison", () => ok("Toronto's GDP per person, other than its population, was $79,249 [tor]."));
  // Found while probing round 4 (same class as R4-1): out-/over- verbs, passives, and the word order the direction rule
  // depends on (subject = first number).
  it("fails 'outranked' in the wrong direction", () => bad("Montréal ($63,925) outranked Toronto ($79,249) [mtl][tor].", 5));
  it("fails 'overshadows' in the wrong direction", () => bad("Montréal ($63,925) overshadows Toronto ($79,249) [mtl][tor].", 5));
  // Changed by final review A2: "per person" stays with the figures.
  it("passes 'outranked' in the right direction", () => ok("Toronto's GDP per person ($79,249) outranked Montréal's ($63,925) [tor][mtl]."));
  it("does not read 'outcome' or 'output' as comparisons", () => ok("The outcome: Toronto's output per person was $79,249 [tor]."));
  it("fails a passive comparison (direction reversed by 'by')", () => bad("Toronto ($79,249) was outpaced by Montréal ($63,925) [tor][mtl].", 5));
  it("fails a FR passive comparison", () => bad("Toronto (79 249 $) est devancé par Montréal (63 925 $) [torf][mtlf].", 5, "fr"));
  it("fails a fronted comparison frame", () => bad("Compared with Toronto ($79,249), Montréal is higher ($63,925) [tor][mtl].", 5));
  it("fails when both values come after the comparative", () =>
    bad("Higher than Montréal's ($63,925) is Toronto's ($79,249) [mtl][tor].", 5));
  it("fails when both values come before the comparative", () =>
    bad("Toronto ($79,249) and Montréal ($63,925): the first is lower [tor][mtl].", 5));
});

describe("fix4 R4-2: ratio and trend verbs by stem", () => {
  it("fails 'fell to'", () => bad("VC fell to $21 million [vc].", 5));
  it("fails 'grew to'", () => bad("Venture capital grew to $21 million (YTD Q3 2026) [vc].", 5));
  it("fails 'rose'", () => bad("Testville's GDP per person rose to $64,853 in 2022 [a].", 5));
  it("fails 'surged'", () => bad("Testville's GDP per person surged to $64,853 in 2022 [a].", 5));
  it("fails 'declined'", () => bad("Testville's GDP per person declined to $64,853 in 2022 [a].", 5));
  it("fails 'increased to'", () => bad("Testville's GDP per person increased to $64,853 in 2022 [a].", 5));
  it("fails FR 'a augmenté'", () => bad("Le PIB par habitant de Testville a augmenté à 64 853 $ en 2022 [f].", 5, "fr"));
  it("fails FR 'a chuté'", () => bad("Le PIB par habitant de Testville a chuté à 64 853 $ en 2022 [f].", 5, "fr"));
  it("fails FR 'en baisse'", () => bad("Le PIB par habitant de Testville, en baisse, était de 64 853 $ en 2022 [f].", 5, "fr"));
  it("fails a trend verb in uncited text", () => bad("Testville's GDP per person was $64,853 in 2022 [a]. It then fell.", 5));
  it("fails 'after doubling'", () => bad("After doubling, Testville's GDP per person was $64,853 in 2022 [a].", 2));
  it("fails 'nearly tripling'", () => bad("Testville's GDP per person was $64,853 in 2022, nearly tripling [a].", 2));
  it("fails 'rose 3-fold' even when the bare digit is in the entry", () => bad("Testville's score of 3 rose 3-fold in 2022 [w].", 2));
  it("fails 'fourfold'", () => bad("Testville's GDP per person grew fourfold to $64,853 [a].", 2));
  it("fails FR 'de moitié'", () => bad("Le PIB par habitant de Testville a été réduit de moitié, à 64 853 $ [f].", 2, "fr"));
  it("passes a policy passage's own 'increasing the ... to $X'", () =>
    ok("The SR&ED change was increasing the annual eligible expenditure limit on which the enhanced credit can be earned to $6 million [sred]."));
});

describe("fix4 R4-3: subject-tied exemptions are positional", () => {
  it("passes 'Science is ahead of startups' on the real card", () => ok("Science is ahead of startups [chsj]."));
  it("passes 'Science remains ahead of startups'", () => ok("In St. John's, science remains ahead of startups [chsj]."));
  it("passes FR 'la science devance les jeunes pousses'", () => ok("À St. John's, la science devance les jeunes pousses [chsjf].", "fr"));
  it("fails a conjunction list before the card phrase", () => bad("Science and Patents & IP are both ahead of startups [chsj].", 5));
  it("fails 'St. John's is in the global top 10% for research'", () => bad("St. John's is in the global top 10% for research [t10].", 5));
  it("still passes the card's own subject for top 10%", () => ok("The share in the global top 10% was 18.2% [t10]."));
});

describe("fix4 R4-4: sentence and list boundaries", () => {
  it("fails an uncited bullet between cited bullets", () =>
    bad("- Testville's GDP per person was $64,853 in 2022 [a]\n- St. John's hosts the province's main university\n- Exampleton's was ≈ 51,200 [b]", 1));
  it("fails an uncited first bullet (a list item is not framing)", () =>
    bad("- Testville hosts the main university\n- Testville's GDP per person was $64,853 in 2022 [a]", 1));
  it("fails an uncited sentence followed by one starting with a digit", () =>
    bad("Testville's GDP per person was $64,853 in 2022 [a]. It hosts a university. 243,478 people lived there in 2025 [u].", 1));
  it("fails an uncited sentence followed by one starting with $", () =>
    bad("Testville's GDP per person was $64,853 in 2022 [a]. It hosts a university. $64,853 was its GDP per person [a].", 1));
  it("fails an uncited line without a full stop", () =>
    bad("Testville's GDP per person was $64,853 in 2022 [a]\nIt hosts a university\nPopulation: 243,478 (2025) [u]", 1));
  it("passes a 3-item bulleted answer, each item cited", () =>
    ok("- GDP per person: $64,853 (2022) [a]\n- Population: 243,478 (2025) [u]\n- Research works per 100k: 1,234.5 (2021-2025) [d]"));
  it("passes * and • bullets", () => ok("* GDP per person: $64,853 (2022) [a]\n• Population: 243,478 (2025) [u]"));
  it("passes a numbered list (markers are not figures)", () =>
    ok("1. Testville's GDP per person was $64,853 in 2022 [a]\n2. Exampleton's GDP per person was ≈ 51,200 [b]\n3) Testville had 243,478 people in 2025 [u]"));
  it("passes a framing line before a list", () => ok("Here is what the atlas shows:\n- GDP per person: $64,853 (2022) [a]"));
});

describe("fix4 R4-5: EN card denominators without a unit are per population", () => {
  it("passes per 100,000 people on a per-100k card", () => ok("Testville had 5.5 patents per 100,000 people [pat]."));
  it("passes per 100,000 residents on the real works card", () => ok("St. John's had 5,732 research works per 100,000 residents [sw]."));
  it("passes per 1,000 people on the real per-1,000 card", () => ok("St. John's had 32.5 employer business locations per 1,000 people [bl]."));
  it("fails per 100,000 workers", () => bad("St. John's had 5,732 research works per 100,000 workers [sw].", 2));
  it("fails per 1,000 businesses", () => bad("St. John's had 32.5 employer business locations per 1,000 businesses [bl].", 2));
});

describe("fix4 R4-6: only the value segment is quotable", () => {
  it("fails a percent that is only in the note", () => bad("St. John's STEM share was 25% [stem].", 2));
  it("fails a note figure from a boundary note", () => bad("St. John's GDP grew 2.55% [gsj].", 2));
  // Changed by fix5 R5-6: plain years anywhere in the entry are quotable as years; a year in no field still fails.
  // Changed by final review A3: a note-only year may not stand next to a value; without a value it still passes.
  it("fails a note year beside a value", () => bad("St. John's GDP was $14,573 million on 2016 boundaries [gsj].", 2));
  it("passes a note year quoted with no value", () => ok("St. John's GDP compares 2016 and 2021 boundaries [gsj]."));
  it("fails a year in no field of the entry", () => bad("St. John's GDP was $14,573 million on 2015 boundaries [gsj].", 2));
  it("passes the value", () => ok("St. John's STEM share was 6.8% in 2021 [stem]."));
  it("still accepts a table id from the source", () => ok("St. John's GDP was $14,573 million in 2022 (table 36-10-0468-01) [gsj]."));
});

describe("fix4 minors", () => {
  it("fails a thin space before bn", () => bad("Testville's GDP was $9,719 bn in 2022 [gm].", 2));
  it("fails two spaces before billion", () => bad("Testville's GDP was $9,719  billion in 2022 [gm].", 2));
  it("fails a non-breaking hyphen before billion", () => bad("Testville's GDP was a $9,719‑billion figure in 2022 [gm].", 2));
  it("passes a thin space before million", () => ok("Testville's GDP was $9,719 million in 2022 [gm]."));
  it("reads a non-breaking hyphen as a minus", () => ok("Testville's growth rate was ‑1.9 in 2022 [k]."));
  it("passes $21m", () => ok("Venture capital was $21m (YTD Q3 2026) [vc]."));
  it("passes $21 mln", () => ok("Venture capital was $21 mln (YTD Q3 2026) [vc]."));
  it("fails $21b", () => bad("Venture capital was $21b (YTD Q3 2026) [vc].", 2));
  it("reads currency-prefixed b and m as scales", () => {
    const v = (t: string) => extractNumbers(t, "en", { answer: true })[0]?.value;
    expect([v("$21m"), v("$21b"), v("$21 bn"), v("$21 mln")]).toEqual([21e6, 21e9, 21e9, 21e6]);
  });
  it("fails $-21", () => bad("Venture capital was $-21 million (YTD Q3 2026) [vc].", 2));
  it("fails négatif de 21", () => bad("Le capital de risque était négatif de 21 millions $ (cumul au T3 2026) [vcf].", 2, "fr"));
  it("passes 'the third quarter of 2026'", () => ok("Venture capital was $21 million year to date in the third quarter of 2026 [vc]."));
  it("passes '3rd quarter of 2026'", () => ok("Venture capital was $21 million through the 3rd quarter of 2026 [vc]."));
  it("passes FR 'troisième trimestre 2026'", () => ok("Le capital de risque était de 21 millions $ au troisième trimestre 2026 [vcf].", "fr"));
  it("fails 'the second quarter of 2026'", () => bad("Venture capital was $21 million in the second quarter of 2026 [vc].", 2));
  it("passes '(median 50)' against the chain legend", () => ok("St. John's patents percentile was 23 (median 50) [chsj]."));
  it("fails '(median 60)'", () => bad("St. John's patents percentile was 23 (median 60) [chsj].", 2));
  it("matches unknown unit tokens case-sensitively", () => bad("Rainfall was 5 MM [pmm].", 2));
});

describe("fix5 R5-1: superlatives by shape", () => {
  it("fails an -est framing sentence", () => bad("Toronto is Canada's wealthiest major city. Its GDP per person was $79,249 in 2022 [tor].", 5));
  it("fails an -est word in the cited sentence", () => bad("Toronto is Canada's wealthiest major city, with GDP per person of $79,249 in 2022 [tor].", 5));
  it("fails 'biggest city'", () => bad("Halifax's population of 544,834 makes it Atlantic Canada's biggest city [hxp].", 5));
  it("fails 'richest economy'", () => bad("Toronto has the richest economy in Canada, at $79,249 per person [tor].", 5));
  it("fails 'strongest economy'", () => bad("Toronto, the country's strongest economy, posted GDP per person of $79,249 [tor].", 5));
  it("fails 'fastest-growing'", () => bad("Halifax is the region's fastest-growing city, with 544,834 people in 2025 [hxp].", 5));
  it("fails G-C6a framing", () => bad("Testville is the richest city in Canada. GDP per person was $64,853 [a].", 5));
  it("fails FR 'la ville la plus riche'", () => bad("Toronto, la ville la plus riche du pays, affichait un PIB par habitant de 79 249 $ [torf].", 5, "fr"));
  it("fails FR 'le plus riche'", () => bad("Toronto affiche le PIB par habitant le plus riche, soit 79 249 $ [torf].", 5, "fr"));
  it("fails 'number one' and 'No. 1'", () => {
    bad("Toronto is number one for GDP per person, at $79,249 [tor].", 5);
    bad("Toronto is No. 1 for GDP per person, at $79,249 [tor].", 5);
  });
  it("does not flag 'interest', 'invest' or 'west'", () => ok("Investors with an interest in the west may invest; Toronto's GDP per person was $79,249 [tor]."));
});

describe("fix5 R5-2: comparatives closed", () => {
  const wrongEn = ["leapfrogged", "edges out", "out-earns", "bests", "edges", "trumps", "is better off than", "is superior to",
    "towers over", "overshoots", "betters", "precedes", "is well over", "is on par with", "is close to"];
  for (const w of wrongEn) it(`fails '${w}'`, () => bad(`Montréal's GDP per person ($63,925) ${w} Toronto's ($79,249) [mtl][tor].`, 5));
  it("fails 'worse than'", () => bad("Toronto's GDP per person ($79,249) is worse than Montréal's ($63,925) [mtl][tor].", 5));
  it("fails an -er adjective without than", () => bad("Montréal ($63,925) is the wealthier city; Toronto is at $79,249 [mtl][tor].", 5));
  it("fails 'more <adjective>' without than", () => bad("Montréal ($63,925) is more prosperous, and Toronto is at $79,249 [mtl][tor].", 5));
  it("fails a negated comparison", () => bad("Toronto's GDP per person ($79,249) is not higher than Montréal's ($63,925) [mtl][tor].", 5));
  it("fails 'no lower than'", () => bad("Montréal's GDP per person ($63,925) is no lower than Toronto's ($79,249) [mtl][tor].", 5));
  it("fails 'similar'", () => bad("Montréal ($63,925) and Toronto ($79,249) have similar GDP per person [mtl][tor].", 5));
  const wrongFr = ["devançait", "devançons", "domine", "l'emporte sur", "bat", "se classe devant", "précède", "devant"];
  for (const w of wrongFr)
    it(`fails FR '${w}'`, () => bad(`Le PIB par habitant de Montréal (63 925 $) ${w} celui de Toronto (79 249 $) [mtlf][torf].`, 5, "fr"));
  it("fails FR 'devançant'", () => bad("Montréal (63 925 $), devançant Toronto (79 249 $), mène le pays [mtlf][torf].", 5, "fr"));
  it("fails FR 'fait mieux que'", () => bad("Montréal (63 925 $) fait mieux que Toronto (79 249 $) [mtlf][torf].", 5, "fr"));
  it("fails FR 'plus riche' without que", () => bad("Montréal (63 925 $) est plus riche, Toronto affichant 79 249 $ [mtlf][torf].", 5, "fr"));
  it("still passes the right-direction than/que forms", () => {
    ok("Toronto's GDP per person ($79,249) is higher than Montréal's ($63,925) [tor][mtl].");
    ok("Toronto's GDP per person ($79,249) is richer than Montréal's ($63,925) [tor][mtl].");
    ok("Le PIB par habitant de Toronto (79 249 $) est plus élevé que celui de Montréal (63 925 $) [torf][mtlf].", "fr");
    ok("Le PIB par habitant de Toronto (79 249 $) devance celui de Montréal (63 925 $) [torf][mtlf].", "fr");   // A2: denominator kept
  });
  it("passes two cited values with no comparison", () =>
    ok("Newfoundland and Labrador attracted $21 million in venture capital across 3 deals (YTD Q3 2026) [nl][nld]."));
});

describe("fix5 R5-3: trends closed structurally", () => {
  const verbs = ["edged up to", "slipped to", "dipped to", "rebounded to", "recovered to", "tumbled to", "ticked up to", "has grown to",
    "went up to", "went down to", "slumped to", "spiked to", "ballooned to", "is up to", "was down to", "softened to", "accelerated to",
    "slowed to", "retreated to", "improved to", "weakened to", "strengthened to", "gained to", "reached a record", "hit a new low of",
    "bounced back to"];
  for (const v of verbs)
    it(`fails '${v}'`, () => bad(`Newfoundland and Labrador venture capital ${v} $21 million (YTD Q3 2026) [nl].`, 5));
  it("fails 'is growing'", () => bad("Newfoundland and Labrador venture capital is growing: $21 million (YTD Q3 2026) [nl].", 5));
  it("fails ', down sharply'", () => bad("Newfoundland and Labrador venture capital was $21 million (YTD Q3 2026), down sharply [nl].", 5));
  it("fails 'from N to N'", () => bad("Venture capital went from 3 to 21 (YTD Q3 2026) [nl][nld].", 5));
  const fr = ["s'est accru à", "a bondi à", "a fléchi à", "s'est replié à", "a glissé à", "a atteint un sommet de", "est passé à"];
  for (const v of fr)
    it(`fails FR '${v}'`, () => bad(`Le capital de risque de Terre-Neuve-et-Labrador ${v} 21 millions $ (cumul au T3 2026) [nlf].`, 5, "fr"));
  it("fails FR 'en croissance'", () => bad("Le capital de risque de Terre-Neuve-et-Labrador, en croissance, atteignait 21 millions $ (cumul au T3 2026) [nlf].", 5, "fr"));
  it("passes the SR&ED policy quote", () =>
    ok("The SR&ED change was increasing the annual eligible expenditure limit on which the enhanced credit can be earned to $6 million [sred]."));
  it("passes 'in'/'for' + year statements", () => {
    ok("Halifax's population was 544,834 in 2025 [hxp].");
    ok("For 2025, Halifax had 544,834 people [hxp].");
  });
  it("does not trigger on located, based, published, per 100,000, or a period", () =>
    ok("Halifax, located in Nova Scotia and based on data published in 2024-10-11, had 8.4 patents per 100,000 people (2017-2021) [hpat]."));
  it("passes FR 'a été de'", () => ok("Le capital de risque de Terre-Neuve-et-Labrador a été de 21 millions $ (cumul au T3 2026) [nlf].", "fr"));
  it("passes 'from 2021 to 2025' (a period)", () => ok("St. John's had 5,732 research works per 100k from 2021 to 2025 [sw]."));
});

describe("fix5 R5-4: exemption hygiene", () => {
  it("fails a method phrase with an empty subject", () => bad("Toronto's Science stage scores above 60 [tch][mchain].", 5));
  it("fails a method phrase after a colon", () => bad("Toronto's science stage is strong: above 60 [tch][mchain].", 5));
});

describe("fix5 R5-5: per person and per capita", () => {
  it("fails per person on a per-100k card", () => bad("Halifax had 8.4 patents per person [hpat].", 2));
  it("fails per capita on a per-100k card", () => bad("Halifax had 8.4 patents per capita [hpat].", 2));
  it("passes per person on a per-person card", () => ok("Toronto's GDP per person was $79,249 in 2022 [tor]."));
  it("passes par habitant on a par-habitant card", () => ok("Le PIB par habitant de Toronto était de 79 249 $ en 2022 [torf].", "fr"));
  it("passes per capita on a per-person card", () => ok("Toronto's GDP per capita was $79,249 in 2022 [tor]."));
});

describe("fix5 R5-6: costly false fails", () => {
  it("passes note years quoted as years", () =>
    ok("Halifax had 8.4 patents per 100k (2017-2021), from CIPO patent data 2024-10-11 [hpat]."));
  it("passes the GDP caveat years", () =>
    ok("Toronto's GDP per person was $79,249 in 2022 [tor]. GDP is published on the 2011-vintage CMA definition, while population uses 2021 boundaries [tor]."));
  it("passes a policy's own year from its vintage", () =>
    ok("Budget 2026 describes up to $750 million in investments [pol1]."));
  it("passes the Nth percentile the card states", () => ok("Halifax's innovation chain puts Science at the 79th percentile [hch]."));
  it("fails a percentile the card does not state", () => bad("Halifax's innovation chain puts Science at the 80th percentile [hch].", 2));
  it("fails a legend that is not exact", () => bad("Halifax's Startups percentile is 55 (Science 100, median 50) [hch].", 2));
  it("still passes '(median 50)' and the exact legend", () => {
    ok("Halifax's Startups percentile is 55 (median 50) [hch].");
    ok("Stage percentiles (0–100, median 50): Startups: 55 [hch].");
  });
  it("passes 'the first three quarters of 2026' as Q3 2026", () =>
    ok("Newfoundland and Labrador attracted $21 million in venture capital across 3 deals in the first three quarters of 2026 [nl][nld]."));
  it("fails 'the first two quarters of 2026'", () =>
    bad("Newfoundland and Labrador attracted $21 million in venture capital in the first two quarters of 2026 [nl].", 2));
});

describe("final A1: comparative shapes in every claim sentence", () => {
  const wrong = ["St. John's is more inventive [pa][pb].", "Halifax is more inventive [pa][pb].", "St. John's is ahead [pa][pb].",
    "St. John's is busier [pa][pb].", "St. John's is busier [pa].", "St. John's comes out on top [pa][pb].", "St. John's is in front [pa][pb]."];
  for (const a of wrong) it(`fails '${a}'`, () => bad(a, 5));
  it("fails FR 'est plus innovante' without values", () => bad("Grand Falls-Windsor est plus innovante [fpa][fpb].", 5, "fr"));
  it("fails FR 'en avance'", () => bad("St. John's est en avance [fpa][fpb].", 5, "fr"));
  it("fails a shape in the uncited framing sentence", () => bad("St. John's is busier. It has 5.5 patents per 100k [pa].", 5));
  it("passes two values with no comparison", () =>
    ok("St. John's has 5.5 patents per 100k and Grand Falls-Windsor has 3.0 patents per 100k [pa][pb]."));
  it("passes the right-direction 'higher than' with two values", () =>
    ok("St. John's has 5.5 patents per 100k, higher than Grand Falls-Windsor's 3.0 [pa][pb]."));
  it("passes 'delivers'", () => ok("St. John's delivers 5.5 patents per 100k [pa]."));
  it("does not flag deliver, consider, cover, discover, gather, enter, encounter, remember", () =>
    ok("Remember that the figures cover, enter, deliver, gather, encounter, discover and consider the measure: St. John's has 5.5 patents per 100k [pa]."));
  it("accepts an id such as F10 that the cited entry contains (live evaluation 2026-12-07)", () =>
    ok("St. John's has 5.5 patents per 100k, placed by postal code (population-weighted FSA, F10) [pa]."));
  it("still checks a letter-glued number the cited entry does not contain", () =>
    bad("St. John's has 5.5 patents per 100k, placed by postal code (F11) [pa].", 2));
  it("does not flag layer, marker, filter, header, user (live test 2026-12-07)", () =>
    ok("The layer, its marker, filter and header tell the user that St. John's has 5.5 patents per 100k [pa]."));
});

describe("final A2: dropped or changed denominators", () => {
  const wrong = ["St. John's has 5.5 patents [pa].", "St. John's has 5.5 patents per resident [pa].",
    "St. John's has 5.5 patents per inhabitant [pa].", "St. John's has 5.5 patents for every resident [pa].",
    "St. John's received $47 in federal innovation funding [fed]."];
  for (const a of wrong) it(`fails '${a}'`, () => bad(a, 2));
  it("fails FR without its denominator", () =>
    bad(`Établissements employeurs${NB}: St. John's en compte 32,5 [blf].`, 2, "fr"));
  it("fails FR 'par résident' and 'pour chaque habitant' on a per-1,000 card", () => {
    bad("St. John's compte 32,5 établissements employeurs par résident [blf].", 2, "fr");
    bad("St. John's compte 32,5 établissements employeurs pour chaque habitant [blf].", 2, "fr");
  });
  it("passes per 100,000 people", () => ok("St. John's has 5.5 patents per 100,000 people [pa]."));
  it("passes per 100k", () => ok("St. John's has 5.5 patents per 100k [pa]."));
  it("passes $47 per person a year", () => ok("St. John's received $47 per person a year in federal innovation funding [fed]."));
  it("passes FR pour 1 000 habitants", () => ok("St. John's compte 32,5 établissements employeurs pour 1 000 habitants [blf].", "fr"));
  it("passes a card whose value has no denominator", () => ok("Halifax's population was 544,834 in 2025 [hxp]."));
});

describe("final A3: note and source years next to a value", () => {
  it("fails a note-only year beside a value", () => bad("St. John's GDP per person was $64,853 in 2011 [gdp].", 2));
  it("fails a note-only year beside a per-person value", () => bad("St. John's received $47 per person in 2025 [fed].", 2));
  it("passes the value's own year", () => ok("St. John's GDP per person was $64,853 in 2022 [gdp]."));
  it("passes a note year with no value number", () => ok("St. John's GDP is published on the 2011-vintage CMA definition [gdp]."));
  it("passes 'on 2021 boundaries' with no value number", () => ok("St. John's population is counted on 2021 boundaries [gdp]."));
  it("passes a source date quoted whole beside a value", () =>
    ok("St. John's has 5.5 patents per 100k (2017-2021), from CIPO patent data 2024-10-11 [pa]."));
});

describe("final C2: misattributed figures", () => {
  it("fails a co-cited value given to the other place", () => bad("St. John's has 3.0 patents per 100k [pa][pb].", 2));
  it("fails the value given to the other cited place", () => bad("Grand Falls-Windsor has 5.5 patents per 100k [pa][pb].", 2));
  it("fails a place that is not cited", () => bad("Toronto has 5.5 patents per 100k [pa].", 2));
  it("fails a value given to its province", () => bad("Newfoundland and Labrador has 5.5 patents per 100k [pa].", 2));
  it("fails another measure's label", () => bad("St. John's has 5.5 research chairs per 100k [pa].", 2));
  it("fails a non-cited region named in the sentence", () =>
    bad("St. John's has 5.5 patents per 100k, unlike Halifax [pa].", 2));
  it("passes the right places", () => {
    ok("St. John's has 5.5 patents per 100k and Grand Falls-Windsor has 3.0 patents per 100k [pa][pb].");
    ok("St. John's, Newfoundland and Labrador, has 5.5 patents per 100k [pa].");
    ok("St. John's has 5.5 patents per 100k and 7.8 research chairs per 100k [pa][rch].");
    ok("Grand Falls-Windsor compte 3,0 brevets pour 100 000 hab. et St. John's 5,5 [fpa][fpb].", "fr");
  });
  it("matches places without accents and with other dashes", () =>
    ok("Montreal's GDP per person was $63,925 in 2022 [mtl]."));
});

import { existsSync, readFileSync } from "node:fs";
import { bodyText } from "./entry";

describe("fix3 self-quote sweep over the real corpus", () => {
  const path = new URL("../../../data/processed/chat/corpus.jsonl", import.meta.url);
  it.skipIf(!existsSync(path))("every non-chain value card passes when quoted as its own value segment", () => {
    const rows: Entry[] = readFileSync(path, "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l) as Entry);
    const cards = rows.filter((e) => e.kind === "card" && e.measure !== "chain" && (e.status === "ok" || e.status === "estimated"));
    const failures: string[] = [];
    for (const e of cards) {
      const seg = bodyText(e).split(/\.\s+(?:Source|Note|Remarque)\b/)[0]!.trim();
      const r = check(`${seg} [${e.id}]`, e.lang, new Map([[e.id, e]]));
      if (r.length) failures.push(`${e.id} :: ${seg.slice(0, 90)} :: ${r.map((x) => x.rule + ":" + x.detail).join(" | ").slice(0, 120)}`);
    }
    console.log(`SWEEP ${cards.length - failures.length}/${cards.length} pass`);
    expect(failures.slice(0, 15)).toEqual([]);
  });
});
