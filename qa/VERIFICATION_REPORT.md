# Phase 2 Verification Report — Atlas of Canadian Innovation

Adjudicator: Phase 2 adversarial QA (fresh context), 2026-11-29/30. Scope: SPEC §3–§9, `data/raw/` as of the Phase 1 run (manifest fetched_at 2026-11-30T04:10–05:13Z). Every number below was recomputed from raw files by the scripts in `qa/audit/` (outputs saved next to each script as `*.out.txt` / `*.out.json`). Nothing in `pipeline/`, `data/`, `docs/`, `.claude/` or `golden_benchmarks.json` was modified.

## Summary verdict

| Severity | Count |
|---|---|
| CRITICAL | **1** |
| MAJOR | **11** |
| MINOR | **11** |
| BLOCKED | **5** |

**Phase 2 gate: FAIL** (1 critical). The geography, population, GDP, CVCA and ISED layers reconcile against primary data. The science layer (OpenAlex) cannot be aggregated to CMAs as stored without producing wrong figures (F1). The grants layer has no defensible CMA attribution yet (F5–F7). Patents/IP are blocked.

## 1. pytest

`.venv\Scripts\python -m pytest pipeline/verify -v -p no:cacheprovider` → **41 passed, 0 skipped, 0 failed (19.9 s)**.

Ways the suite passes on wrong data (detail in F8):

| Test | Weakness |
|---|---|
| `test_cma_plus_noncma_gdp_matches_provincial_total_within_table` | 2% tolerance; true max error is 0.0025%. Dropping any CMA under 2% of its province (e.g. Belleville = 0.58% of ON, Drummondville = 1.05% of QC) still passes. |
| `test_cvca_heat_map_reconciles` | Compares the worker's `parsed.json` to golden values that were copied from the same `parsed.json`. Never reads the HTML. |
| `test_ised_cluster_headline_figures` | Reads the worker's `snippets.json`, not the HTML. |
| `test_openalex_counts_cover_every_threshold_institution` | Compares two worker-written files with each other. Checks types and 0 ≤ top10 ≤ works only, not values. |
| `test_canary_city_point_in_polygon` | Uses coordinates that the worker wrote into golden; only the CMA/PR layers. |
| `test_population_table_has_41_cmas_and_111_cas` | Sound (strict filters, DGUID typing). |
| All `test_phase1_reconciliation.py` tests | `raw()` **skips**, not fails, when a raw file is missing. A clone without data passes green. |

## 2. Integrity

`qa/audit/a01_integrity.py`: all 60 manifest paths exist. **49/49 sha256 + byte sizes match.** 11 entries have `sha256: null` (both OpenAlex files, the land-cover TIFF, the CVCA `parsed.json`, the ISED `snippets.json`, 4 CKAN package JSONs, `_discovery_research_chairs.json`, `_cube_metadata.json`). One file on disk is not in the manifest: `data/raw/nrcan/landcover-2020-overview.json`.

I re-downloaded 3 small primary files with UA `canada-innovation-atlas-qa/0.1`:
- `36100468-eng.zip`: HTTP 200, sha256 `5622eafe…c0` — **identical** to the cached copy.
- ISED GIC page: sha256 `f625d9b0…9f` — **identical**.
- CVCA Q3 2026 page: bytes identical in length (317,735). The sha256 differs only because of randomized chart element `id=` UUIDs. The content is unchanged.

Independent re-parse of the raw HTML:
- **CVCA:** the heat map section gives Canada $4.3B / 397 deals. The 13 provinces sum to **$4,301.6M / 397 deals**. Ontario is $2,205.0M / 166 deals. The top 4 provinces are $4,193.6M = **97.49%**. The heading is "YTD Q3 2026 Venture Capital Heat Map", so it is year-to-date, not Q3 alone; the Q3-only figure in the prose is $1.35B / 129 deals. **Golden values confirmed.**
- **ISED:** "718 announced projects", "3,681 project partners", "$3.68B+ co-invested", "$1.37B in program funds", and the 5 cluster labels are all confirmed. The page also says **"Last updated on September 30, 2026"** directly under the figures (see F15).

## 3. Geography (`qa/audit/a02_geography.py`)

- Unique codes in the boundary layers: PR 13, ER 76, CD 293 (every CDUID prefix = PRUID). CMA/CA: 41 type B + 102 D + 9 K = **41 CMAs + 111 CAs** in 156 features. The 4 cross-border units each have 2 parts: Ottawa–Gatineau 505, Hawkesbury 502, Campbellton 330, Lloydminster 840.
- Cross-table key agreement:
  - 17-10-0148-01 (2025): 152 CMA/CA codes, the exact same set as the boundaries.
  - 33-10-1176-01: 41 CMA DGUIDs = boundary CMAs.
  - 36-10-0468-01 (2022): 41 CMA codes = boundary CMAs.
- 16 canary cities, checked a different way (ER layer PRUID, FSA layer first letter vs province, FSA representative point → CMA/CA):
  - 15/16 pass outright.
  - **Saskatoon** (52.1332, −106.6700) is in *no* FSA polygon by `covers()`, yet its distance to S7L is 0.00 km. This is caused by invalid geometry (F9).
  - **Yellowknife:** X1A's representative point falls outside the Yellowknife CA (F10).
- Borders (0.005° grid plus a 2 km buffer):
  - Ottawa–Gatineau: the ON and QC parts overlap by 3.45e-5 deg² (≈0.30 km²); 2 of 39,527 grid points have a PR ≠ part PRUID.
  - Lloydminster: clean (11,202 points).
  - Hawkesbury: parts overlap 8.9e-6 deg².
  - Campbellton: PR–PR overlap 3.8e-6 deg², and 1 point in no province.
  - Large point misassignments are unlikely, but sliver points can be counted in both Ottawa–Gatineau parts.

## 4. Per-region hand audit (10 regions)

Sources and filters:
- **Pop:** 17-10-0148-01, `REF_DATE=2025` (July 1, 2025), `Gender == "Total - gender"`, `Age group == "All ages"`, DGUID type S0503 (CMA) / S0504 (CA). Whole-unit rows only, never the S0505/S0506 part rows.
- **GDP:** 36-10-0468-01, `REF_DATE=2022`, `UOM=Dollars`, `SCALAR_FACTOR=millions`, joined on the 3-digit CMA code. Ottawa–Gatineau = ON part 88,014 + QC part 17,810. GDP/capita = GDP × 1,000,000 / **2022** population.
- **Business:** 33-10-1176-01 (title "June 2026"; REF_DATE is coded "2026-01"), `Employment size == "Total, with employees"`, `NAICS == "Total, all industries [1]"`, joined on DGUID `2021S0503<uid>`. No status or symbol flags.
- **Science:** `openalex/institution_counts_2021_2025.json` (works 2021–2025, lineage filter), institution lat/lon point-in-polygon on `cma_ca_2021.geojson`, all parts of a CMAUID merged. "Dedup" removes counted children whose ancestor is also counted in the same CMA. Per 100k uses 2025 population.
- **Grants:** both attribution routes in `a05_grants.py`. **Neither is fit for display** (F5–F7).
  - Route A: Proactive Disclosure rows for owner_org nserc/sshrc/cihr; latest amendment per ref_number; `agreement_start_date` 2021-04-01..2026-03-31; `agreement_value` (dollars, multi-year commitment); postal code → FSA → FSA representative point → CMA.
  - Route B: council payment files (NSERC FY2021–25, SSHRC FY2021–24, CIHR 2021-22..2025-26 `AmountPaidFY`); institution name → modal Proactive Disclosure postal code.

| Region | Type | Pop 2025 | GDP 2022 ($M) | GDP/cap 2022 ($) | Employer businesses Jun-2026 | per 1,000 pop | OpenAlex works 2021–25 (naive sum / lineage-dedup) | top-10% works (naive / dedup) | dedup works per 100k | dedup top-10% per 100k | Grants Route A ($M, per cap) | Grants Route B ($M, per cap) | VC (CMA) | Patents / IP retention |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Toronto | CMA | 7,108,874 | 522,379 | 79,249 | 262,535 | 36.9 | 387,617 / 304,267 | 72,401 / 55,260 | 4,280 | 777 | 3,385.9 ($476) | 3,092.6 ($435) | N/A | BLOCKED |
| Montréal | CMA | 4,597,837 | 279,501 | 63,925 | 139,898 | 30.4 | 256,395 / 227,689 | 47,352 / 41,305 | 4,952 | 898 | 3,803.9 ($827) | 2,134.4 ($464) | N/A | BLOCKED |
| Vancouver | CMA | 3,088,036 | 202,459 | 70,909 | 121,423 | 39.3 | 156,443 / 139,375 | 30,303 / 26,858 | 4,513 | 870 | 1,876.4 ($608) | 1,849.8 ($599) | N/A | BLOCKED |
| Kitchener–Cambridge–Waterloo | CMA | 701,568 | 40,274 | 64,138 | 18,531 | 26.4 | 47,334 / 44,618 | 9,807 / 9,184 | 6,360 | 1,309 | 559.4 ($797) | 562.9 ($802) | N/A | BLOCKED |
| Calgary | CMA | 1,836,012 | 129,957 | 81,851 | 65,650 | 35.8 | 68,798 / 54,997 | 12,564 / 9,696 | 2,995 | 528 | 886.0 ($483) | 745.9 ($406) | N/A | BLOCKED |
| Ottawa–Gatineau | CMA (ON+QC) | 1,700,014 | 105,824 (88,014 + 17,810) | 67,448 | 42,163 | 24.8 | 169,781 / 124,654 | 29,516 / 21,421 | 7,333 | 1,260 | 1,108.2 ($652) | 817.1 ($481) | N/A | BLOCKED |
| Halifax | CMA | 544,834 | 30,305 | 60,826 | 15,804 | 29.0 | 36,300 / 34,154 | 6,310 / 5,886 | 6,269 | 1,080 | 610.7 ($1,121) | 509.9 ($936) | N/A | BLOCKED |
| Saskatoon | CMA | 378,475 | 26,516 | 78,877 | 11,602 | 30.7 | 24,658 / 22,310 | 4,203 / 3,700 | 5,895 | 978 | 285.1 ($753) | 332.0 ($877) | N/A | BLOCKED |
| Greater Sudbury | CMA | 194,278 | 12,176 | 67,534 | 4,693 | 24.2 | 5,307 / 5,143 | 773 / 744 | 2,647 | 383 | 13.4 ($69) ⚠ | 7.0 ($36) ⚠ | N/A | BLOCKED |
| Whitehorse | CA | 39,584 | **N/A (CA; no official GDP)** | N/A | **N/A (CAs not in 33-10-1176-01)** | N/A | 578 / 490 | 109 / 97 | 1,238 | 245 | 5.0 ($126) | 11.0 ($277) | N/A | BLOCKED |

Vintages: population July 1, 2025 (release 2026-01-14); GDP reference year 2022 (release 2025-12-04); business counts June 2026 (release 2026-08-14); OpenAlex publication years 2021–2025 (fetched 2026-11-30, 2026 in-progress counts excluded); grants fiscal 2021-22..2025-26 (SSHRC only to 2024-25).

Notes on the table:
- **GDP/cap:** dividing 2022 GDP by 2025 population (an easy mistake) understates it by 7–14%; Calgary drops from $81,851 to $70,782 (F12).
- **Whitehorse business counts:** the only row is the Whitehorse **CSD** (DGUID 2021A00056001009) = 1,594. That is not the CA and must not be shown as one.
- **Greater Sudbury grants (⚠)** are understated: the NSERC council file alone books **$22.77M** to "Laurentian University of Sudbury" for FY2021–25, but name matching attributes only $6.1M (F5).
- **Co-authorship double counting** remains even in the dedup columns. In Toronto, the lineage-deduped sum (304,267) is 2.23× the University of Toronto alone (136,301); affiliated hospitals marked "related", not "child", co-author heavily with UofT. The exact figure needs distinct-work counts per CMA from the API (not called, per instructions).
- **Lineage double counting**, measured exactly: Toronto 83,350 of 387,617 (21.5%); Ottawa–Gatineau 45,127 (26.6%); Calgary 13,801 (20.1%); Montréal 28,706 (11.2%).
- **VC:** CMA-level VC is **not available** in current raw data. The CVCA heat map is provincial. The page also has a "Top 10 Canadian Cities/Administrative Centres" list (YTD Q3 2026) at **municipality** level, e.g. Calgary 39 deals / $449.6M; Toronto 110 / $1,832.2M; Ottawa ON 13 / $185.9M; Waterloo 22 / $38.5M + Kitchener 6 / $106.7M. It is not a CMA measure, covers only 10 cities, and must not be substituted.

## 5. Findings

### CRITICAL

**F1 — OpenAlex "umbrella" institutions are geocoded to a single city and carry lineage counts that include all their descendants, so CMA science totals are wrong.** (`a09`, `a10`)
- **Evidence (`institution_counts_2021_2025.json`):**
  - "Gouvernement du Québec": 45,616 works, geocoded to **Saguenay**.
  - "Ministère de la Santé et des Services Sociaux (Québec)": 45,254, geocoded to Québec City.
  - "Université du Québec" (network, which includes UQAM in Montréal, INRS and others): 39,524, geocoded to Québec City.
  - "Government of Canada": 21,698, geocoded to Ottawa.
  - "Ministry of Health": 3,128, geocoded to Victoria.
- **Consequences** (point-in-polygon sum, the method the Phase 1 data is built for):
  - **Saguenay ranks #1 in Canada at 29,141 works per 100k.** 45,616 of its 49,596 works (92%) come from "Gouvernement du Québec".
  - Québec CMA reaches 16,641 per 100k; 30% of it comes from the MSSS super-parent alone.
  - 42 institutions have lineage counts more than 2× their own `counts_by_year` (e.g. Gouvernement du Québec 45,616 vs 65 own works).
- **Fix:**
  - Count per CMA with distinct works: query `authorships.institutions.id` (not lineage) for the institutions inside each CMA, OR-joined in one filter, so co-authored works are counted once.
  - Or at minimum drop every institution that is an ancestor of another counted institution, and drop `type in {government, funder}` umbrella records. Assign their children by the children's own coordinates.
  - Add a test: no CMA may take more than 50% of its works from one non-education institution.

### MAJOR

**F2 — Double counting in science sums.**
- **Evidence:** lineage double counting is Toronto 83,350 / 21.5%, Ottawa–Gatineau 26.6%, Calgary 20.1% (§4). The naive national sum of institution works is 1,798,568, which is not a count of Canadian papers. Co-authorship double counting is on top of this.
- **Fix:** distinct-work counting per CMA (see F1). Label the measure "works with ≥1 author in CMA".

**F3 — HQ and city-centroid geocoding in OpenAlex.**
- **Evidence:** 1,298 of 2,185 institutions share just 47 coordinate pairs; 199 sit at 43.70643, −79.39864 and 105 at 45.41117, −75.69812. Federal departments with national field staff are all placed in Ottawa: NRCan 5,876 works, AAFC 5,777, ECCC 4,802, DFO 3,734, PHAC 2,486. 90 institutions fall outside any CMA/CA.
- **Fix:** exclude or flag federal departments (HQ bias, SPEC §7). Geocode from ROR addresses where coordinates are a city centroid. Disclose the share of a CMA's works that comes from centroid-geocoded institutions.

**F4 — OpenAlex counts are unverifiable and partly inconsistent.**
- **Evidence:**
  - Neither OpenAlex file has a sha256.
  - The counts file is worker-derived (not the API response), and the only test compares it with the worker's other file.
  - 623 of 2,185 institutions (28.5%) have a lineage count below 0.9× their own 2021–25 `counts_by_year` sum. Examples: Department of National Defence 1,123 vs 6,256; Centre for Biodiversity Genomics 291 vs 1,522.
- **Fix:** store the raw API responses (URL, meta.count, timestamp) per query, hashed. Explain or resolve the gap between the lineage filter and `counts_by_year` before use.

**F5 — Grants have no CMA-grade geography, and both attribution routes fail.** (`a05`)
- **Geographic fields:** NSERC and SSHRC files have Institution + Province only. CIHR has an institution code plus a city (Institutions sheet). Only Proactive Disclosure has `recipient_postal_code`/`recipient_city`, and its NSERC rows are often keyed to individual researchers with **no postal code** ("Litzgus, Jacqueline (Laurentian University)").
- **Route A (postal code):** $187.4M of NSERC, $61.6M of SSHRC and $55.8M of CIHR have no FSA match.
- **Route B (name match):** CIHR $1,363.1M (21.6%) unmatched; Laurentian NSERC $22.77M in the council file, but only $6.1M reaches Sudbury.
- **The routes diverge:** Montréal $3,803.9M (A) vs $2,134.4M (B); Ottawa–Gatineau $1,108.2M vs $817.1M.
- **Fix:** build an audited institution → CMA crosswalk keyed on NSERC OrganizationID, CIHR institution code (with its city) and SSHRC institution names. Geocode each institution once (campus-level where it matters), and test that ≥ 98% of dollars attach.

**F6 — Grant unit and aggregation traps (wrong by multiples if summed naively).**
- **Evidence:**
  - Proactive Disclosure: 282,827 tri-council rows but only 210,977 unique agreements. Summing every amendment row gives NSERC **$8,863.5M vs $5,544.4M** (+60%) for latest amendments.
  - CIHR: summing `TotalAmountAwarded` across the 5 fiscal-year files gives **$31,312.6M** vs **$6,296.5M** actually paid (`AmountPaidFY`).
  - Proactive Disclosure `agreement_value` is a multi-year commitment dated by start date; council files are annual payments. The two must never be mixed.
- All amounts are in dollars (median Proactive Disclosure agreement $40,000; NSERC FY totals $1.31–1.43B/yr; CIHR $1.21–1.32B/yr), not thousands.
- **Fix:** use council payment files (`AmountPaidFY`, `AwardAmount`, `Amount-Montant`) for the Science indicator. Dedupe Proactive Disclosure by `(owner_org, ref_number)` taking the max amendment_number. Add unit tests for both traps.

**F7 — Uneven grant coverage, and the "SSHRC" file is inflated by tri-agency programs.**
- **Coverage:** SSHRC covers FY2021–FY2024 only (no 2025-26), while NSERC and CIHR have 5 fiscal years. A 5-year sum understates SSHRC by about 20%.
- **Inflation:** the SSHRC file includes the tri-agency Research Support Fund ($466.5M in FY2024 alone), CFREF ($59.8M), CRC ($64.2M), NFRF ($71.4M) and CBRF/BRIF ($70.0M). These are not social-science grants.
- **HQ booking:** NSERC books $9.6M to itself (Ottawa, "Home Office" batch rows such as parental leave). SSHRC rows from earlier fiscal years appear in later files (11 FY2022 rows in the FY2023 file; 15 in the FY2024 file).
- **Fix:** fetch SSHRC 2025-26 or truncate all councils to the common window. Separate the tri-agency programs (show or exclude explicitly). Exclude council self-bookings. Assign rows by their `Fiscal_Year` field, not by file name.

**F8 — Tests that pass on wrong data.** See §1.
- **Fix:**
  - GDP reconciliation tolerance → 0.01%, plus an explicit assertion that each province's CMA set equals the boundary CMA set.
  - Re-parse the CVCA and ISED HTML inside the tests.
  - Make missing raw files **fail** when `PHASE ≥ 2`.
  - Add value-level OpenAlex checks (F1, F4).

**F9 — Server-side generalization produced invalid (self-intersecting) polygons in every layer.**
- **Evidence:** PR 11/13, ER 51/76, CD 139/293, CMA/CA 46/156, FSA 300/1,643. The Saskatoon canary point returns no FSA by `covers()` although it is 0.00 km from S7L. `shapely.intersection` on PR raised `TopologyException: side location conflict`. The Ottawa–Gatineau parts overlap by ≈0.30 km².
- **Fix:** run `make_valid` (or `buffer(0)`) on load and record it in the manifest. Assign points by nearest polygon within 200 m when `covers()` misses. Add a validity test and a test that no point is assigned to two parts of one CMA.

**F10 — FSA → CMA by representative point misassigns CAs and drops many FSAs.**
- **Evidence:** the representative point of Yellowknife's X1A FSA falls outside the Yellowknife CA (0.0% area share), so Yellowknife postal codes attach to no CA. 390 of 1,643 FSAs map to no CMA/CA.
- **Fix:** use area- or population-weighted FSA → CMA shares (or the Postal Code Conversion File, if licensed). At minimum use FSA ∩ CMA area share ≥ 50%, and flag FSAs that straddle units.

**F11 — Business and startup coverage gaps.**
- **Evidence:**
  - 33-10-1176-01 has the 41 CMAs plus CSDs only, with **no CAs**. CSDs outside CMAs are listed only if they have ≥ 10 businesses (table note 2), so the 111 CAs cannot be rebuilt completely.
  - Counts are statistical *locations* (a multi-store firm counts once per store; note 1), and StatCan advises against using them as a time series (note 3). They are an employer-business density, not "startups".
  - The candidate openings table, 33-10-0722-01, is **91.5% suppressed** at its published grain (8,023,968 'x' of 8,770,632 rows).
  - GEO names are ambiguous: "Quebec" (CMA, no accent); "Kingston" ×4; "Halifax" ×2.
- **Fix:** join by DGUID only. Show CAs as N/A for business density. Label the measure "employer business locations per 1,000". Never zero-fill suppressed openings.

**F12 — Vintage mixing in per-capita measures.**
- **Evidence:** GDP 2022 ÷ population 2025 understates GDP per capita by 7–14% (Calgary −13.5%). Grants and works span 2021–25 but would be divided by a 2025 point estimate.
- **Fix:** divide by the same-year population (GDP) or the window-average population (2021–2025 for flows). State the vintage on every label.

### MINOR

- **F13 — Mixed file encodings.** NSERC FY2023 and SSHRC FY2021 are cp1252; the other NSERC/SSHRC files are UTF-8. A UTF-8 reader fails or garbles "Université du Québec à Montréal". StatCan CSVs are clean UTF-8: Montréal and Québec are intact (an earlier "�" was the Windows console, not the data). Fix: detect the encoding per file; test that French names round-trip.
- **F14 — StatCan GEO-label inconsistencies.** 36-10-0468-01 uses en dashes ("Kitchener – Cambridge – Waterloo") where the other tables use hyphens. Its DGUID vintages mix 2011/2016/2021 prefixes for the same 2021 CMAs. Fix: join on the 3-digit CMA code.
- **F15 — GIC "as of" date understated.** The page says "Last updated on September 30, 2026", but golden has `as_of_verified: false` and SPEC §9 says "Not confirmed" because the snippet extractor missed it. The page footer says "Date modified: 2026-11-18". Fix: set `as_of_verified: true` with this evidence.
- **F16 — SPEC §6.1 overstates GDP precision.** It says "2022: all within 0.002%"; New Brunswick 2022 is −0.0025% (`a07`). Otherwise confirmed: all 10 provinces with CMAs reconcile within 0.0025% in 2021 and 2022, and PR/T + enclaves = Canada within 0.0001%.
- **F17 — "Total -" rule doesn't fit every table.** 33-10-1176-01's totals are "Total, with employees" / "Total, all industries [1]"; `is_total_row()` matches neither. REF_DATE "2026-01" denotes the June 2026 release; take display labels from the cube title.
- **F18 — Provenance gaps.** 11 manifest entries have no sha256; `landcover-2020-overview.json` is not in the manifest.
- **F19 — Stale or archived tables still in `data/raw`.** 17-10-0135-01 (archived, 2016 boundaries), 27-10-0024-01 (archived, ends 2013), 33-10-0304-01 (December 2020). Builders must not read them. Also, 17-10-0005-01 reaches 2026 while CMA population ends at 2025, so provincial and CMA population vintages differ.
- **F20 — CVCA labelling.**
  - "Average deal" is computed on disclosed-value deals: Ontario 2,205.0/166 = $13.3M vs the stated $14.2M.
  - Figures are restated each quarter: Q1 2026 went from $936M to $1.62B; YTD Q3 2025 from $4.9B to $4.4B.
  - Label it "YTD Q3 2026 (Jan–Sep), as published Nov 2026, subject to revision".
  - 0-deal jurisdictions (PE, YT, NT, NU) show $0.0, which is a reported zero, not suppression.
- **F21 — Land cover CRS.** The overview inherits EPSG:3979 (Lambert conformal) at ≈2.8 km nearest-neighbour pixels. It must be reprojected to ESRI:102001 before tessellation (SPEC §4).
- **F22 — Duplicate population rows for cross-border units.** 17-10-0148-01 carries whole + part rows for the 4 cross-border CMA/CAs: Ottawa–Gatineau 1,700,014 = 1,325,788 (ON) + 374,226 (QC). Summing by province with S0503 + S0505 rows double counts. The existing test filters correctly; builders need the same guard.
- **F23 — A Canada Research Chairs source already exists in raw.** SPEC §10 says CRC has no source, but the SSHRC expenditure file already contains "Canada Research Chairs" payments by institution ($64.2M in FY2024), because SSHRC's TIPS administers them.

### BLOCKED

- **B1 — Patents (USPTO PatentsView):** the legacy S3 bucket returns 403, and the Open Data Portal needs an API key.
- **B2 — Patents (OECD REGPAT):** access is on request only.
- **B3 — Domestic IP Retention Rate:** depends on B1/B2. **BLOCKED, not zero.**
- **B4 — CMA-level VC:** CVCA gives provinces only (plus a municipal top-10). Scaleup capital at CMA level cannot pass Phase 2.
- **B5 — Atlas of AI compute and talent sources (C6):** not identified. CA GDP is N/A by design until the imputation (`is_estimated: true`) is built.

## 6. Data vintage per layer

| Layer | Source | Vintage | Status |
|---|---|---|---|
| Boundaries | StatCan ArcGIS 2021 cartographic, generalized 0.001° | 2021 SGC | OK after `make_valid` (F9) |
| Population | 17-10-0148-01 | July 1, 2025 (rel. 2026-01-14) | OK |
| GDP | 36-10-0468-01 | 2022, basic prices, $ millions (rel. 2025-12-04) | OK, CMAs only |
| Business counts | 33-10-1176-01 | June 2026 (rel. 2026-08-14) | CMAs only |
| Business openings | 33-10-0722-01 | to Aug 2026 | 91.5% suppressed |
| R&D | 27-10-0273-01 (to 2025, has CMA rows); 27-10-0341-01 (2024) | — | Not audited per CMA |
| Science | OpenAlex | works 2021–2025, fetched 2026-11-30 | Fails (F1) |
| Grants | NSERC FY2021–25; SSHRC FY2021–24; CIHR 2021-22..2025-26; Proactive Disclosure | — | Fails (F5–F7) |
| VC | CVCA | YTD Q3 2026 (Jan–Sep), published Q3 report | Provincial only |
| GIC | ISED page | last updated 2026-09-30 | OK |
| Land cover | NRCan 2020 | 2020 | OK (reproject) |
| Patents | — | — | BLOCKED |

## 7. Suppressed cells encountered (`a08_suppression_scan.py`)

The audit-region tables have **no** suppressed cells: 17-10-0148-01, 36-10-0468-01 and 33-10-1176-01 all have 0 empty values and 0 status flags.

Elsewhere:

| Table | Suppressed / flagged |
|---|---|
| 33-10-0722-01 | 8,023,968 'x' + 94,328 '..' |
| 27-10-0341-01 | 34,383 'x'; 49,236 empty |
| 27-10-0273-01 | 34,647 '..', 281 'x', 11,638 '0s' |
| 33-10-0164-01 | 53,467 '..', 322 'x' |
| 33-10-1167-01 / 33-10-1207-01 | 2,906 / 2,487 '..' |
| 36-10-0222-01 | 16,067 '..' |
| 17-10-0005-01 | 4,914 '..' |

Status codes A–E are quality grades, not suppression. "0s" is a true zero rounded and must not be treated as missing. Every 'x', '..' and 'F' must be N/A and excluded from averages (CLAUDE.md rule 3).

## 8. Known biases to disclose

- **HQ grant booking:** national bodies book centrally (NSERC $9.6M self-booked; tri-agency programs booked to SSHRC). Institution-paid ≠ research site: CIHR has separate "Institution Paid" and "Research Institution" fields.
- **HQ science geocoding:** federal departments and provincial ministries are placed at capitals (F1, F3).
- **High-growth definitions:** Eurostat uses >10%/yr over 3 years with 10+ employees; StatCan BIGS uses >20%/yr (72.8% cumulative over 3 years), ≥10 employees and ≥4 years old. Never put them in one table without a footnote.
- **Residence vs workplace:** Census and LFS employment are by place of residence; business counts are by establishment location; GDP is by place of production. Commuter CMAs mix these.
- **Co-authorship double counting:** summing institutions over-counts co-authored works (F2).
- **Statistical locations:** business counts count each location of a multi-location firm, inflating hub CMAs where head offices and branches cluster.
- **Fiscal vs calendar years:** grants are April–March; OpenAlex and VC use calendar years.

## 9. Reproduce

```
.venv\Scripts\python qa\audit\a01_integrity.py
.venv\Scripts\python qa\audit\a02_geography.py
.venv\Scripts\python qa\audit\a03_pd_tricouncil_extract.py <scratch_dir>      # streams 2.46 GB grants.csv
cd qa\audit; ..\..\.venv\Scripts\python a04_science_openalex.py
..\..\.venv\Scripts\python a05_grants.py <scratch_dir>
..\..\.venv\Scripts\python a06_pop_gdp_business.py
..\..\.venv\Scripts\python a07_gdp_reconcile.py
..\..\.venv\Scripts\python a08_suppression_scan.py
```

`a09` and `a10` (OpenAlex consistency and super-parent checks) ran as inline scripts; their outputs are in `qa/audit/a09_openalex_consistency.out.txt` and `qa/audit/a10_quebec_superparent.out.txt`. `xlsx_lite.py` is a standard-library XLSX reader (openpyxl is not installed). Set `PYTHONIOENCODING=utf-8` on Windows consoles.

## 10. Re-audit (Phase 2, round 2)

Date: 2026-11-30. Same stance and constraints as before: no edits outside `qa/`, `.env` not read, no OpenAlex API calls, no commits. New scripts are `qa/audit/b01_*` to `b07_*`, each with its `.out.txt`.

- **Mutation testing** (`b05_mutation_tests.py`) ran on a temporary copy of the repo subset in the session scratchpad, never on the real data.
- **Boundary checks:** `b02_processed_boundaries.py` was too slow on the full FSA layer and was superseded by `b02b_processed_key_cases.py`.

### 10.1 What I re-ran

- **pytest:** `.venv\Scripts\python -m pytest pipeline/verify -v -p no:cacheprovider` → **47 passed** (53 s). Output in `b04_pytest.out.txt`.
- **Integrity** (`a01_integrity.py`, output `b03_integrity.out.txt`):
  - 61 of 62 manifest entries match on sha256 and size, with 0 mismatches.
  - `nrcan/landcover-2020-overview.json` is now listed.
  - **`data/raw/openalex/cma_distinct_works_2021_2025.json` still has `sha256: null`.** This is the file that now drives every CMA science score.
- **CMA distinct-works layer** (`b01`, `b01b`, `b06`, `b07`):
  - All queried ids fall inside their CMA on both the raw and the processed layer.
  - No excluded umbrella record was queried.
  - No institution falls in two CMA/CAs.
  - Ottawa–Gatineau is one row (CMAUID 505, PRUIDs 24 and 35).
- **Processed boundaries** (`b02b`, `b02c`):
  - All 5 layers have the same features, keys and properties (in order) as raw.
  - 0 invalid and 0 empty geometries.
  - The provenance sha256 matches raw.
  - The largest CMA/CA area change versus raw `buffer(0)` is 0.042% (Sylvan Lake).

### 10.2 Status of round-1 findings

| # | Sev. (round 1) | New status | Evidence / remaining issue |
|---|---|---|---|
| F1 | CRITICAL | **RESOLVED** | See detail below the table. |
| F2 | MAJOR | **RESOLVED** | Toronto now has 196,875 distinct works; the round-1 lineage-deduped sum was 304,267, so co-authorship double counting was about 35%. Values are lower bounds where institutions > 100 (coverage 96.67–99.99%). |
| F3 | MAJOR | RESOLVED-BY-RULING (disclosure only) | §5.7 requires disclosure and an HQ badge. The exclusion rule itself treats federal departments inconsistently; see **N1**. |
| F4 | MAJOR | **OPEN, downgraded to MINOR** | Hashes: 61/62; the new CMA file is unhashed, and the manifest test does not assert sha256. The two OpenAlex count bases still disagree: Guelph's distinct count is 17,521, below the University of Guelph's own `counts_by_year` of 22,068 (its filter count is 16,815). `coverage_pct` and the umbrella thresholds use `counts_by_year`, while the query uses the works filter. |
| F5 | MAJOR | RESOLVED-BY-RULING (conditional) | The crosswalk ruling addresses the finding. It sets no numeric pass mark: an "audited match rate" with no minimum. A crosswalk through OpenAlex/ROR geocodes also inherits the F3 HQ geocoding. Phase 3 must add a threshold test (suggest ≥ 98% of dollars matched per council). |
| F6 | MAJOR | RESOLVED-BY-RULING | Payments only, Proactive Disclosure deduplicated, no mixing. Adequate. |
| F7 | MAJOR | RESOLVED-BY-RULING | Tri-agency programs separated, common window 2021-22 to 2024-25, self-bookings excluded. Adequate. |
| F8 | MAJOR | **OPEN** | GDP is fixed: dropping Belleville, Drummondville or the Ottawa–Gatineau QC part, scaling Toronto by 1.0005, and a ×1000 unit error **all fail**. The CVCA/ISED tests now parse raw HTML; missing raw now fails at Phase 2. New gaps are under N-T below. |
| F9 | MAJOR | **RESOLVED** (validity) | 0 invalid of 2,181 features; F9's TopologyException no longer occurs. Residual slivers and gaps are listed under **N5**. |
| F10 | MAJOR | **OPEN** (ruling does not fix it) | Area-weighting fails the very case cited. FSA X1A covers 273,151 km² and only **0.05%** of it lies in the Yellowknife CA, so area weights send nearly all Yellowknife postal codes to the NT non-CMA residual. |
| F11 | MAJOR | RESOLVED-BY-RULING | Locations, CMA-only, DGUID joins, 33-10-0722 at provincial level only. Adequate. |
| F12 | MAJOR | RESOLVED-BY-RULING | Adequate for GDP. Ambiguous for 5-year flows (works 2021–25, grants 2021-22 to 2024-25); see N6. |
| F13 | MINOR | OPEN | Mixed encodings unchanged; no ruling. |
| F14 | MINOR | OPEN | Unchanged (F11's DGUID-join ruling covers business counts only). |
| F15 | MINOR | **RESOLVED** | Golden `as_of_verified: true`; the test asserts "Last updated on September 30, 2026" from raw HTML; I confirmed the string is on the page. |
| F16 | MINOR | **RESOLVED** | SPEC §9 now says 0.0025%. |
| F17 | MINOR | OPEN | No change to the total-row helper. |
| F18 | MINOR | RESOLVED (listed files) | The one new unhashed file is tracked under F4. |
| F19 | MINOR | OPEN | Archived tables still in raw; no builder guard yet. |
| F20 | MINOR | OPEN | CVCA labelling unchanged. |
| F21 | MINOR | OPEN | Reprojection is a Phase 3 task. |
| F22 | MINOR | OPEN | No builder guard yet. |
| F23 | MINOR | RESOLVED-BY-RULING | F7 ruling: CRC records become the C2 layer. |

**F1 detail:**
- "Gouvernement du Québec" is excluded.
- Ministère de la Santé et des Services Sociaux (Québec) is kept, but only its 89 direct works count, not its 45,254 lineage works.
- Saguenay: **3,608** distinct works = **2,120 per 100k** (was 29,141 per 100k).
- Québec: 39,519 = **4,373 per 100k** (was 16,641).
- The national top 10 per 100k now starts Kingston 14,439, Guelph 9,567, Sherbrooke 6,654, which is plausible for university towns.

#### Updated science numbers for the 10 audit regions

Distinct works 2021–2025 from `cma_distinct_works_2021_2025.json`; per 100k uses July 1, 2025 population.

| Region | Distinct works | Top-10% works | Top-10% share | Works per 100k | Top-10% per 100k | Coverage % | Institutions (queried) |
|---|---|---|---|---|---|---|---|
| Toronto | 196,875 | 34,186 | 17.4% | 2,769 | 481 | 96.67 | 815 (100) |
| Montréal | 152,379 | 26,486 | 17.4% | 3,314 | 576 | 96.68 | 588 (100) |
| Vancouver | 105,426 | 19,867 | 18.8% | 3,414 | 643 | 98.53 | 367 (100) |
| Kitchener–Cambridge–Waterloo | 41,924 | 8,402 | 20.0% | 5,976 | 1,198 | 100 | 90 (90) |
| Calgary | 50,935 | 9,044 | 17.8% | 2,774 | 493 | 99.8 | 177 (100) |
| Ottawa–Gatineau | 79,083 ⚠ N1 | 13,166 | 16.6% | 4,652 | 774 | 98.05 | 423 (100) |
| Halifax | 29,466 | 5,145 | 17.5% | 5,408 | 944 | 99.99 | 105 (100) |
| Saskatoon | 20,758 | 3,470 | 16.7% | 5,485 | 917 | 100 | 58 (58) |
| Greater Sudbury | 4,449 | 626 | 14.1% | 2,290 | 322 | 100 | 23 (23) |
| Whitehorse (CA) | 391 | 76 | 19.4% | 988 | 192 | 100 | 14 (14) |

The other metrics in the §4 table are unchanged. Grants stay "not fit for display" until the F5 crosswalk exists.

### 10.3 New findings

**N1 — MAJOR: the umbrella rule treats federal departments inconsistently, so Ottawa–Gatineau science (and federal field-lab output everywhere) is wrong by an unknown amount.** (`b01`, `b06`)

The rule decides from where a body's *children* are geocoded, and those geocodes are themselves HQ-biased (F3). Result: some departments are dropped entirely, others are kept whole in Ottawa.

Dropped entirely: 32,411 own works geocoded to Ottawa–Gatineau.

| Department | Own works dropped | Why it is a problem |
|---|---|---|
| Agriculture and Agri-Food Canada | 8,591 | Includes the Ottawa Research and Development Centre |
| National Research Council Canada | 8,279 | Its largest campuses are in Ottawa |
| Environment and Climate Change Canada | 5,648 | — |
| Fisheries and Oceans Canada | 4,735 | Its labs are in Nanaimo, Sidney, Mont-Joli, St. John's; that output is lost from every CMA |
| Canadian Forest Service | 2,047 | — |
| Canadian Food Inspection Agency | 1,417 | — |
| Canadian Space Agency | 149 | Its HQ really is in Longueuil (Montréal CMA): a false positive |

Kept whole in Ottawa:

| Body | Own works kept | Why it is a problem |
|---|---|---|
| Natural Resources Canada | 5,773 | Kept because its children, the Canadian Forest Service and the Geological Survey, are both geocoded to Ottawa, though their centres are across Canada |
| Department of National Defence | 6,256 | — |
| Public Health Agency of Canada | 3,023 | The National Microbiology Laboratory is in Winnipeg |
| Statistics Canada | 1,961 | — |
| Health Canada | 1,819 | — |
| Government of Canada | 944 | — |

Ottawa–Gatineau's 79,083 works (4,652 per 100k) are therefore deflated by the exclusions and inflated by the kept HQ bookings, with no bound on the net error.

Fix: treat all HQ-geocoded federal and provincial departments by one rule, not by where their children happen to be geocoded. Either exclude all of them and disclose the excluded total per CMA, or keep all of them and badge them. Prefer attributing their works by author affiliation strings or ROR site addresses. Add a test listing every `type == government` institution and its treatment.

**N2 — MAJOR: economic regions have no science source.**
- §5.7 forbids summing institutions, and the new file covers CMA/CAs only.
- Science is a scoring stage for the 76 ERs (SPEC §3, §5.2), so ER Track 1/Track 2 scores would run without Science or fall back to a forbidden sum.
- Fix: run the same distinct-works query per ER (institutions point-in-polygon on the processed ER layer).

**N3 — MINOR: 33 CAs have no row** in the distinct-works file (e.g. Bathurst, Corner Brook, Edmundston, Estevan) because no OpenAlex institution is geocoded there. The ruling does not say whether these are N/A or 0. CAs are not scored, but this must be stated.

**N4 — MINOR: whole-CMA rows are labelled with a province-part name.**
- CMAUID 505 is labelled "Ottawa - Gatineau (partie du Québec / Quebec part)" but carries the whole CMA's value.
- 330 is labelled "Campbellton (New Brunswick part …)" and 840 "Lloydminster (Saskatchewan part …)".
- Cause: `names.setdefault` takes the first part's feature name.
- Fix: take display names from the 17-10-0148-01 whole-unit GEO, and join on `cmauid`.

**N5 — MINOR: slivers and gaps remain after `make_valid`.**
- The Saskatoon canary point is still in **no** FSA on the processed layer. It sits in a 3–5 m gap between S7L (3 m away) and S7K (5 m away), so this is a generalization gap, not invalidity.
- The Ottawa–Gatineau ON/QC parts still overlap by 0.300 km²; Hawkesbury's by 0.077 km².
- 35 pairs of neighbouring CMA/CAs overlap by up to 0.628 km² (Bathurst–Miramichi; Port Hope–Oshawa 0.522; Kitchener–Cambridge–Waterloo–Guelph 0.292).
- No OpenAlex institution currently falls in two units (`b07`), but `openalex_cma.assign_cmas` silently takes `hits[0]`.
- Fix: add a nearest-within-50 m fallback and an explicit tie-break, and test both.

**N6 — MINOR: method and labelling details in the new layer.**
- The docstring says coverage is "≥ 96.7% everywhere"; the actual minimum is 96.67% (Toronto).
- Capping queries at 100 institutions biases the largest CMAs low by up to about 3%, and coverage is measured on the `counts_by_year` basis, not the query basis (F4).
- The F12 ruling should say "window-average population (2021–2025)" for multi-year flows.

**N-T — test gaps that keep F8 OPEN** (`b05`; each mutation was applied to the temp copy and **passed**):
1. Saguenay distinct works reset to the old inflated 49,596 → `test_cma_distinct_works_layer` **passes**.
2. "Gouvernement du Québec" deleted from `umbrellas_excluded` and added to Saguenay's `queried_ids` → **passes**. The test only asserts that "Université du Québec" is excluded.
3. Toronto distinct works +100,000 → **passes**. The member-sum bound is skipped whenever any queried institution has < 10 works, which is true of every large CMA.
4. Vancouver's row deleted → **passes**. There is no check that all 41 CMAs are present.
5. CVCA raw HTML with Alberta +$10M and BC −$10M → **passes**. Only the total, Ontario and top-4 are pinned; per-province values and deals are not.
6. In the real repo the manifest test passes with `sha256: null` on the new file; it never asserts sha256.
7. `test_processed_boundaries_are_valid_and_complete` never compares processed geometry or area with raw. A 0.5° shift of the Saskatoon polygon passes; only a 2° shift is caught, by the canary test.

Fixes:
- Pin all 13 CVCA provinces (deals and dollars) in golden.
- Assert all 41 CMAs are present, that known umbrellas (Gouvernement du Québec, Université du Québec) are excluded, and that `distinct_works ≤ Σ` member counts using `counts_by_year` when lineage counts are missing.
- Assert that no CMA exceeds a plausibility bound per 100k without an allow-list entry.
- Assert sha256 is non-null for every manifest entry.
- Compare processed vs raw area per feature (≤ 0.1%).

### 10.4 Updated verdict

| Severity | Round 1 | Round 2 (open) | Items |
|---|---|---|---|
| CRITICAL | 1 | **0** | — |
| MAJOR | 11 | **4** | F8, F10, N1, N2 |
| MINOR | 11 | **12** | F4 (downgraded), F13, F14, F17, F19, F20, F21, F22, N3, N4, N5, N6 |
| BLOCKED | 5 | **5** | B1–B5 unchanged |

### 10.5 Gate statement

**Phase 2 gate (CLAUDE.md: 0 critical failures): PASS. Phase 3 may start**, with these conditions:

- The 4 open MAJOR items bind the layers they touch.
- **Science** (F8 test gaps, N1 umbrella inconsistency, N2 no ER source): CMA science scores, and anything derived from them, must not be displayed until N1 and N2 are fixed and the N-T tests are added.
- **Grants** (F10 FSA weighting, plus the F5 crosswalk): no grant layer may be displayed until the crosswalk exists with a tested match rate and FSA weighting is population-based.
- **Patents/IP** (B1–B3) remain BLOCKED and must render as "not available", never as 0.

## 11. Main-session follow-up after round 2 (2026-11-30)

Written by the main session, **not** independently re-audited. A third adjudicator pass should confirm it before Phase 3 displays any layer.

### 11.1 Changes

- **F4 closed.** `cma_distinct_works_2021_2025.json` was written before `record()` began hashing automatically. It was backfilled, and all 62 manifest entries now carry sha256 and bytes.
- **F8 closed.** The fixes:
  - A new test, `test_manifest_hashes_match_files`, verifies the sha256 and size of every manifest entry, so any edit to a raw file after fetch fails.
  - All 13 CVCA provincial rows are pinned in `golden_benchmarks.json` and checked from the raw HTML.
  - The CMA distinct-works test now requires a row for every CMA/CA that has a geocoded non-umbrella institution, and that Gouvernement du Québec is excluded.
  - The upper-bound check now runs only where every queried institution has a count; before, it was silently skipped.
  - Repaired boundaries are compared with raw:
    - Features that were valid in raw must be unchanged (`equals_exact`).
    - Repaired features must keep their area within 1% and match the envelope of every raw ring within 0.01°. That catches the round-2 0.5° Saskatoon shift.
  - Suite runtime is 67 s. The first version of the geometry check, a symmetric difference plus `buffer(0)` on raw, took more than 10 minutes and would have exceeded the Stop gate's 600 s pytest budget, so it was replaced.
- **Corruption trials** were run in place on two files, each with a backup, restored afterwards with its hash re-verified:

  | Corruption | Result |
  |---|---|
  | Saguenay set back to 49,596 works | **fails** (hash test) |
  | CVCA Alberta +$10M / BC −$10M | **fails** (hash test and pinned rows) |

- **New upstream defect found while testing (MINOR, resolved by repair).** For some areas, ArcGIS returns several outer shells as one GeoJSON Polygon. FSA B2G is an example: Shapely reads the extra shells as holes, giving raw bounds of about 0.0007° × 0.002° against a true extent of about 0.45° × 0.5°. `make_valid` rebuilds it as a 37-part MultiPolygon, so raw boundaries must never be used for point-in-polygon work.
- **Rulings.** N1, N2, F10, F5 (≥ 98% dollar match), N3, N4 and N6 are recorded as **Phase 3 entry conditions** in `docs/SPEC.md` §5.8. Each condition blocks *display* of the affected layer, not the start of Phase 3.

### 11.2 Verdict after follow-up

| Severity | Count | Items |
|---|---|---|
| CRITICAL | **0** | — |
| MAJOR (open) | **3** | N1 (government science bodies treated inconsistently), N2 (no ER science source), F10 (FSA → CMA needs population weights) |
| MINOR | 12 | N3–N6 and round-1 minors; see §10 |
| BLOCKED | 5 | B1 PatentsView key, B2 OECD REGPAT, B3 IP retention (depends on B1/B2), B4 CMA-level VC, B5 AI compute/talent sources |

**Gate: PASS (0 CRITICAL).** Phase 3 may start.
- CMA and ER science scores and the grant layer stay hidden until their §5.8 conditions are met.
- Patents, IP retention and CMA-level VC render as "not available", never 0.

## 12. Phase 5: Playwright MCP live audit (2026-11-30)

**Setup.** Run by the main session using Playwright MCP (`@playwright/mcp@0.0.85`, pinned in `.mcp.json`).
- The target is the production build (`npm run build`, then `vite preview` on http://localhost:4173), at a 1440×900 viewport.
- Not independently re-audited.

### 12.1 Results

| Check | Result |
|---|---|
| Console errors / warnings | **0 / 0** after fix P5-1 (the first load had 1 error: `favicon.ico` 404) |
| Uncaught exceptions | **0** |
| HTTP status of JSON assets | All **200**. The 7 initial files load at start; the 3 corridor insets load on demand. **0 × 404** |
| Lenses | 4 displayable lenses switched (terrain, GDP per person, business density, VC). Each gives a distinct canvas render (4 unique fingerprints) and its own legend. The 4 gated lenses are disabled; forcing one by script is now refused (P5-2) |
| Presets | All 6 work. The 3 corridor presets load their 10 km inset and show the "10 km detail" badge; Atlantic, North and Canada refit the national grid |
| Inspectors | Toronto, Kitchener-Cambridge-Waterloo, Montréal, Calgary and Vancouver were opened from the rankings table; Whitehorse (a CA) by a map click. Details below |
| Rankings | Sorted by GDP per person both ways; `aria-sort` updates; unavailable values sort last |
| Region Explorer | 41 dots. Axes offer only the 4 cleared measures. Log ticks are rounded. Size-by-population toggles. A dot click selects the city on the map and in the inspector |
| EN ↔ FR | `<html lang>`, title, legend, numbers and disclaimer all switch. **No English** remains in buttons, headings or the legend in French |
| Phone (375 px), from Phase 4 | No horizontal scroll |
| Stop gate (pytest + `npm run build`) | **Pass** |

**Inspector details.**
- Toronto shows population 7,108,874 and GDP $522,379M; Calgary shows GDP per person $81,851. All match the Phase 2 independent recomputation (§4).
- Blocked metrics read "Not available", science reads "Pending verification", and the diagnosis names its missing stages.
- Whitehorse shows ≈ estimates with an "estimated" badge, and its business figures are N/A because CAs are not published.

### 12.2 Defects found and fixed

| # | Found in | Defect | Fix |
|---|---|---|---|
| P5-1 | Console | `favicon.ico` 404, the only console error | Added `web/public/favicon.svg` and linked it |
| P5-2 | Lens test | A gated lens forced by script was accepted; the app fell back to terrain, and no data leaked | `App.tsx` refuses any lens whose layer is not displayable |
| P5-3 | Whitehorse inspector | N/A rows did not say why | The inspector shows the data's note for `na` as well as `blocked` |
| P5-4 | Screenshot (b) | City labels overlapped in the corridor view | Labels are placed largest city first, right then left of the dot, and skipped when they would collide |
| P5-5 | Screenshot (c) | Montréal's marker sat on a hex outside its own CMA | `hexgrid.city_hexes` prefers the nearest hex owned by the CMA/CA; 123 of 152 now sit on their own hex, and the other 29 CAs own none. A new test enforces this |
| P5-6 | Screenshot (c) | With the 10 km inset active, the selection outline was drawn on the 20 km grid over 10 km fills | CMA selection and highlight outlines use the inset grid when the inset covers them |
| P5-7 | Screenshot (d) | Explorer labels collided (Edmonton / Ottawa–Gatineau) | The same collision rule; the selected city's label always shows |

After the fixes, all four screenshots were re-captured and visually re-checked.

### 12.3 Departures from the Phase 5 script (not defects)

- **"At least 5 lenses":** only 4 lenses may display. Science, innovation chain, federal reach and patents are gated by SPEC §5.8, so all 4 displayable lenses were tested, plus the refusal of the gated ones.
- **"Science vs VC" scatter:** not possible. Science is gated, and VC exists only by province. The Explorer was tested on the cleared measures.
- **"National Chain-Break view":** the chain lens is not computable (patents and scale-up are blocked). Screenshot (a) shows the national default (GDP per person) view instead.
- **Remaining cosmetic nit:** in the Montréal close-up, the Drummondville label touches the zoom buttons.

### 12.4 Screenshots (`qa/screenshots/`)

- `a_national_view.png`: national view, GDP-per-person lens
- `b_qc_windsor_10km.png`: Windsor–Québec corridor with the 10 km inset
- `c_inspector_montreal.png`: Montréal inspector with its CMA selected on the 10 km grid
- `d_region_explorer.png`: Region Explorer (knowledge-intensive business density vs GDP per person)

### 12.5 Deploy as a static site

```powershell
.venv\Scripts\python -m pipeline.builders.run_phase3   # regenerate web/public/data from data/raw (no network)
cd web; npm ci; npm run build                           # writes web/dist (site + data)
```

`web/dist/` is a self-contained static site with relative paths (`base: "./"`); upload it to any static host. No server code or runtime keys are needed. Before publishing:
1. Set `FEEDBACK_URL` in `web/src/config.ts` (CUSTOM_SPEC C10).
2. Re-audit N1 and N2 if the science layer is to be switched on.

### 12.6 Phase 5 verdict

The exit criteria are met: 0 console errors, 0 uncaught exceptions and 0 JSON 404s, with every scripted interaction exercised, and seven defects found and fixed. Open items carried forward:
- `FEEDBACK_URL` is unset.
- N1 and N2 are not re-audited, so science stays hidden.
- Patents, CMA-level VC, cluster beacons, and AI compute and talent sources are still blocked.
- F5 and F10 (grant crosswalk; population-weighted FSA mapping) are still open.

## 13. Re-audit of N1 and N2 (science layer)

Date: 2026-11-30. Independent adversarial pass. No OpenAlex calls, `.env` not read, nothing edited outside `qa/`, no commits.

- **Scripts.** `qa/audit/c01_*` to `c08_*`, each with its `.out.txt`. `c09_pytest_science.out.txt` holds the science-related pytest run (7 passed).
- **Concurrent edits.** During the audit the working tree carried uncommitted changes by another session (cluster beacons, B6). They do not touch the science files, `openalex_cma.py`, `metrics.py` or the science gating.

### 13.1 Method

| Script | What it checks |
|---|---|
| `c01_reproduce_membership` | Re-runs `assign_cmas`, `assign_ers`, `umbrellas` and `government_excluded` offline on `institutions_ca.json`. Compares the stored exclusion sets, member counts and `queried_ids` in both files |
| `c02_government_bodies` | Every `type == "government"` record and its treatment. Excluded works per CMA. Bodies of other types that look province-wide or governmental. Named cases |
| `c03_rank_sensitivity` | Ranks the 41 CMAs on works per 100k: as built; with every excluded government record added back (upper bound D + own works); and with kept province-wide non-government-typed bodies removed |
| `c04_er_audit` | Brute-force point-in-polygon on the repaired ER layer, without STRtree. Province consistency. 32 named institutions. The 2 ERs with no data. Single-institution dominance |
| `c05_centroid_geocodes` | Institutions geocoded to a province or country centroid |
| `c06_per_capita_recompute` | Recomputes 5 CMAs and 5 ERs from the raw 17-10-0148-01 and 17-10-0150-01 zips, read independently of `metrics.py`. N3 status |
| `c07_small_counts_scores` | Science stage scores compared with how small the works count is |
| `c08_integrity` | Manifest sha256 and bytes. `coverage_pct`. The top-100 cap. The bound "distinct ≤ Σ member filter counts". ER and CMA rows that have the same members |

### 13.2 What is confirmed correct

- **Reproducible.** Offline recomputation gives exactly the stored 320 government and 15 umbrella records. Both files carry identical exclusion sets.
- **Membership.** All 119 CMA/CA rows and all 74 ER rows have the same members and the same top-100 `queried_ids`, with 0 mismatches. No excluded id is queried. No unit has members but no row.
- **N2 assignment.**
  - Brute-force point-in-polygon agrees with the pipeline for all 6,200 institutions, with 0 multi-hits.
  - The 10 required spot checks and 22 more all land in the correct ER. Examples: UNBC → Cariboo, Lakehead → Northwest, Mount Allison → Moncton–Richibucto, CNL Deep River → Kingston–Pembroke, Maurice Lamontagne → Bas-Saint-Laurent.
  - ER rows and CMA rows with the same members give the same counts (Halifax 29,057 in both; Fredericton 7,794).
- **The 2 ERs without data have no institutions with output.** South Coast–Burin Peninsula contains 1 institution with 0 works; Nechako contains 2 with 0 works. Both show `na`.
- **N6 per capita.** All 10 hand recomputations match `metrics.py` to the cent on works per 100k, top-10% share and mean population.
  - CMAs: Ottawa–Gatineau 4,291.13; Toronto 2,881.46; Montréal 3,410.82; Saskatoon 5,878.73; Yellowknife 229.14.
  - ERs: Montréal 7,160.31; Ottawa 4,346.24; Calgary 2,830.03; Yukon 344.11; Banff–Jasper–RMH 820.08.
  - Using 2025 population instead of the 2021–25 mean would have biased these 2–8% low.
- **N3.** The 33 CAs with no row all show `science_works_per_100k` with status `na` and value null, never 0. No CMA has a row with 0 works. The inspector shows the `na` note (P5-3).
- **Integrity.**
  - Manifest sha256 and bytes match the files for `cma_distinct_works`, `er_distinct_works`, `institutions_ca` and `institution_counts`.
  - Distinct ≤ Σ member filter counts holds on all 19 rows where it can be checked.
- **Top-100 cap.** It binds 9 CMAs and 10 ERs. Minimum coverage is 96.63% (Montréal CMA) and 96.85% (Toronto ER). The docstring's "≥ 96.7% everywhere" is slightly wrong; see m4.
- **Canadian Space Agency.** Kept in Montréal (149 works; HQ and its own research centre are in Longueuil). Sensible.
- **Umbrella rule (non-government).** It now drops 15 records, all of them real networks or HQ-geocoded national bodies: Université du Québec, Horizon, Vitalité, NL Health Services, Genome Canada and national NGOs. No campus with its own output is dropped. Network records that inflate a city without being typed government are covered under m1.

### 13.3 N1 rank impact (`c03`)

**What is excluded.** 320 records with 68,336 own works.
- 56,120 of those works are geocoded to Ottawa–Gatineau: 44.7% of its D + excluded.
- The other capital CMAs lose 1–7%: Québec 6.7%, Victoria 6.9%, Halifax 6.4%, Winnipeg 3.2%, Toronto 1.2%.

**Rank among the 41 CMAs on works per 100k.**

| Case | Ottawa–Gatineau rank | Any other CMA |
|---|---|---|
| As built | 12 | — |
| All exclusions added back (upper bound) | 3 | moves ≤ 2 ranks |
| Realistic estimate | about 7 | — |

The realistic estimate comes from round 2:
- Keeping about 19.8k own works of government bodies (NRCan, DND, PHAC, StatCan, HC, GoC) raised Ottawa's distinct count by 9.7k (79,083 against 69,356).
- That is about 0.5 distinct works per own work.
- At that ratio Ottawa would have about 97k works, about 6,000 per 100k, which is rank 7.

Taking province-wide bodies that are not typed "government" out of their CMAs moves no CMA by more than 1 rank.

**Conclusion:** the rule is a material choice for Ottawa–Gatineau only, which is why it needs disclosure (M1). It does not bias any other CMA materially.

### 13.4 Findings

**M1 — MAJOR: the display disclosures that make the N1 rule acceptable are not built.** (SPEC §5.7 F3, §5.8 N6)

- `web/public/data/*` contains none of these:
  - the `government_excluded` totals;
  - the list of excluded records;
  - an Ottawa–Gatineau "HQ attribution" badge;
  - a note on the top-100 cap.
- `HowToRead.tsx` says government output "is reported as government totals rather than credited to one city", but no totals are shown anywhere. A grep for `government_excluded`, "Agri-Food", "HQ" and "68,336" over the bundle and the components found only the Wonders rule text.
- Ottawa ranks 12 as built, about 7 if government output were kept, and 3 at the bound (§13.3). Without this disclosure a public ranking misleads.

Required before display:
- national and provincial government science totals (68,336 works, 320 records), listing the top bodies;
- the Ottawa–Gatineau HQ badge, and a note for the other capital CMAs that lose more than 3%;
- disclosure of the top-100 cap on How to read: 9 CMAs and 10 ERs are lower bounds, by up to 3.4%.

**M2 — MAJOR: the top-10% share is computed on tiny counts and carries half of the Science stage.** (`c07`)

There is no minimum count. Examples:

| Region | Works | What it gets |
|---|---|---|
| North Coast ER | 63 | Share 47.6%, 99th percentile; Science stage **63.5, "strong"** |
| Notre Dame–Central Bonavista Bay ER | 9 | Science stage 52.0 |
| Northern SK ER | 5 | Science stage 53.4 |
| Northeast BC ER | 4 (1 in the top 10%) | Science stage 49.3 |
| Drummondville CMA | 36 | Science stage 50.0, the median |

The inspector draws these as stage bars and colours any value over 60 as strong.

Fix: set `science_top10_share_pct` to `na` below a minimum count (suggest fewer than 200 distinct works), rank only the units above it, and add a test.

**M3 — MAJOR: one ER is scored on an institution geocoded to Alberta's province centroid.** (`c04`, `c05`)

- The Alberta Machine Intelligence Institute (Amii, Edmonton; 690 own works) has `geo.city = "Alberta"`, at (52.28, −117.47).
- That point falls in the **Banff–Jasper–Rocky Mountain House** ER, where Amii is 79% of member output.
- The ER shows 792 works and 820 per 100k, rank 36 of 74. Without Amii it would have at most about 100 works and about 105 per 100k, around rank 50.
- At CMA level Amii falls in no CMA, so Edmonton loses at most 1.1%, which is negligible.
- The other centroid geocodes are trivial: Sentinelle Nord 17 works, Grassy Narrows 13, and two records with 1 work each.

Fix:
- Never point-in-polygon a geocode whose `geo.city` is a province, a territory or "Canada".
- Re-geocode it from ROR or drop it, and report it.
- Add a test.

**m1 — MINOR: the N1 rule depends on OpenAlex's `type` field, so it is uniform in text but not in effect.** (`c02`)

Each case below moves a CMA by at most 2 ranks and 5 percentile points, so none is rank-material.

- **Province-wide health bodies are split by type.**
  - Excluded (typed government): Nova Scotia Health Authority (1,657, Halifax), Ontario Health (771) and INSPQ (1,172, Québec).
  - Kept (other types): Alberta Health Services (4,605, Edmonton), Public Health Ontario (1,307, Toronto), Saskatchewan Health Authority (685), Shared Health (258) and BC Cancer Agency (3,960).
  - The Provincial Health Services Authority is typed government but kept, because Vancouver is not a capital (509).
  - NSHA is Halifax's main research hospital system. Including it would lift Halifax from rank 9 to at best 7.
- **Federal bodies kept in Ottawa** because they are not typed government: Bank of Canada 1,088, Canadian Blood Services 906, CRC 187, CNSC 125.
- **Local bodies excluded only because they sit in a capital:** City of Toronto 89, Toronto Public Health 127, Ville de Québec 148, City of Edmonton 43, Winnipeg Regional Health Authority 135. By contrast, the City of Calgary (150) is kept.
- **Government labs in capitals are excluded**, contrary to §5.8's "lab location where OpenAlex has the lab as its own institution":
  - NCFAD Winnipeg 200, Canada Grain Commission and Grain Research Lab 209, InnoTech Alberta 134, DRDC Valcartier 104.
  - DRDC Suffield, in Medicine Hat, is kept.
- **A provincial ministry HQ outside a capital is kept:** Ontario MNRF in Peterborough (713 own works). That is up to 18% of Peterborough's 3,886; its rank would move from 24 to about 26.
- **The test is narrower than N1 asked.** `test_uniform_government_rule` checks 7 names and the Space Agency. It does not list every government record and its treatment.

**m2 — MINOR: Whitehorse and Yellowknife (both CAs) lose 73% and 91% of their output to territorial-government exclusions.**
- They lose 421 and 507 works, and show 153 and 52.
- Territorial bodies such as the Yukon Geological Survey do local research.
- CAs are not ranked, but their displayed values need a caveat.

**m3 — MINOR: geocode edge cases.**
- **Outside every ER.** 14 institutions (53 works) fall in no ER polygon. Some sit in coastal gaps 0.001–0.004° away (N5).
  - One is Conne River Health (1 work), 0.001° outside South Coast–Burin.
  - With a nearest-polygon fallback, that ER would show 1 work instead of `na`.
- **Wrong province.** 5 institutions (72 works) are geocoded in a different province from their `geo.region`. Example: Heritage College, Gatineau → Ottawa ER.
- **Ranked as 0.** North Central MB has a row with D = 0, and that 0 is ranked.
  - Its only member, Ag Quest, has a `counts_by_year` count but returns 0 from the works filter.
  - This is the F4 count-basis mismatch.

**m4 — MINOR: labels and docs.**
- Two ERs are both labelled "Northeast" in `metrics/er.json` (ON 3590 and BC 5980). ER names need a province qualifier.
- The docstring says coverage is "≥ 96.7% everywhere"; the actual minimum is 96.63% (Montréal CMA).
- Athabasca University is 95% of the Athabasca–Grande Prairie–Peace River ER. It is an online university headquartered in Athabasca, so the location is correct, but this needs an inspector note.

### 13.5 Verdict

| Severity | Count | Items |
|---|---|---|
| CRITICAL | 0 | — |
| MAJOR | 3 | M1 (disclosures and government totals not shown), M2 (top-10% share on tiny counts), M3 (Amii centroid geocode in Banff–Jasper–RMH ER) |
| MINOR | 4 | m1 (type-driven inconsistencies, ≤ 2 ranks), m2 (territorial CAs), m3 (geocode edges), m4 (labels and docs) |

**Status of the original conditions.** The counts are correct, reproducible and hash-verified.
- N2, N3 and N6 are **closed**.
- N1 is **closed as a rule**, with m1 as its residual. It is **not closed as a display** (M1).

VERDICT: science layer must stay hidden

The layer may be switched on once all of the following hold:
1. **M1:**
   - The government science totals and the list of excluded records are in the bundle and on How to read.
   - Ottawa–Gatineau carries the HQ badge, and the other capital CMAs carry a note.
   - The top-100 cap (lower bounds, ≤ 3.4%) is disclosed.
2. **M2:** the top-10% share is `na` below a minimum count, with a test.
3. **M3:** centroid geocodes are re-geocoded or excluded, Banff–Jasper–RMH is recomputed, and a test covers it.
4. **Recommended:** the m2 caveat on Whitehorse and Yellowknife, and province-qualified ER names (m4).

M1 and M2 need no re-fetch. M3 needs one of two things:
- a re-run of `openalex_cma.py`, which needs the network;
- or a recorded exclusion of the Amii record, applied in the builder.

## 14. Re-check of M1–M3

Date: 2026-11-30. Same constraints as §13: no OpenAlex calls, `.env` not read, edits only under `qa/`, no commits.

| Script | What it does |
|---|---|
| `qa/audit/c10_recheck_m1_m3.py` | Re-checks M1–M3 |
| `qa/audit/c12_quebec_city_label.out.txt` | Holds the output of an inline check of the "Québec" city label |
| `qa/audit/c13_er_gov_rank.py` | Tests how ER ranks change when excluded government works are added back |
| `c11_pytest_full.out.txt` | Holds the full pytest run: **97 passed** |

### 14.1 Shared checks

- **Hashes.** The OpenAlex files were re-fetched at 09:47 UTC. Their manifest sha256 matches the files.
- **Unlocated set.**
  - Recomputing `unlocated()` offline gives exactly the stored 11 records (841 works).
  - The CMA and ER files carry the same set.
  - No unlocated id is queried.
- **Membership.** It reproduces with 0 mismatches for all 119 CMA/CA rows and all 74 ER rows.

### 14.2 Status of each item

**M3 (centroid geocodes): RESOLVED.**
- Amii (690 works) is excluded.
- Banff–Jasper–RMH now has 148 works and 153.25 per 100k, rank 49 of 74 (it was 820, rank 36).
- No two records with different city names share one point, so no other province centroid is in use.
- The "Québec" carve-out is right: Laval, CHU de Québec and other records named "Québec" are real Québec City sites.
- Residue (MINOR, folded into m3):
  - About 15 records carry city "Québec" (geonames 6325494) but coordinates elsewhere, each with 1–61 works.
  - Most of those coordinates are the real site, such as Nunavik RBHSS at Kuujjuaq.
  - SAAQ (11 works) is placed in Outaouais.
- The test pins Amii only. It does not check that every province, territory or country city name is caught (MINOR).

**M2 (top-10% share on tiny counts): RESOLVED.**
- Every unit under 200 works has share `na`; there are no exceptions in either direction.
- The share is now ranked over 37 CMAs and 46 ERs.
- No unit under 1,000 works is "strong" except one:
  - Swift Current–Moose Jaw ER has 318 works, a share of 18.6%, and a stage of 63.55, which is "strong".
  - The 95% CI on its share is ±4.3 points, wider than much of the spread between ERs.
  - This is MINOR (m5). Suggest raising the threshold to 500 works, or flagging shares whose CI spans the median.
- North Coast, Notre Dame, Northern SK and Drummondville now score on works per 100k alone, all below 11.

**M1 (disclosures): PARTLY RESOLVED; it stays MAJOR at the economic-region level.**

Done at CMA level:
- `science_context.json` matches the raw file: 320 government records with 68,336 works; 15 umbrellas with 4,125; 11 unlocated with 841; cap 100.
- `by_cma` gives Ottawa–Gatineau 98 records and 56,120 works, plus every other capital and Whitehorse/Yellowknife (which closes m2).
- The CMA inspector shows the government-HQ note and a coverage note when coverage is below 100%.
- How to read gains "How research output is counted", with the totals, the largest government bodies, the overlap caveat and the top-100 cap.

That is adequate for CMAs. What is still open:

- **M1-ER — MAJOR (open).** The ER inspector (`Inspector.tsx`, `selection.level === "er"`) shows works per 100k and share with **no** government note and **no** coverage note. `science_context.json` has no `by_er`. The ER ranks this leaves unexplained (`c13`):

  | ER | Rank as built | Excluded government works | Estimate (½ added back) | Bound (all added back) |
  |---|---|---|---|---|
  | Ottawa | 10 | 55,985 | 2 | 1 |
  | Capitale-Nationale | 7 | 2,753 | 7 | 5 |
  | Northwest Territories | 40 | — | 35 | 22 |
  | Yukon | 41 | — | 38 | 29 |

  The same misleading gap that M1 closed for Ottawa–Gatineau remains for the Ottawa ER.

  Fix:
  - Add a `by_er` block: government records and works per ER, using `assign_ers` on the excluded records, plus ER `coverage_pct`.
  - Render the same two notes in the ER inspector.
  - Extend `test_science_disclosures_are_in_the_bundle` to cover the Ottawa ER (3510).

- **m6 — MINOR.** The Region Explorer scatter adds science axes when the layer displays. It marks GDP-flagged dots but would not mark Ottawa–Gatineau's science value.
  - The F3 ruling asks for a badge on the score itself.
  - Add a marker in the Explorer, and on any rankings column if science is added there.

**Unchanged, as stated by the main session:** m1 (type-label inconsistencies), m3 (coastal-gap ERs and wrong-province placements) and m4 (duplicate "Northeast"; the inspector shows the province beside the name, which is enough for the inspector).

### 14.3 Verdict

| Severity | Count | Items |
|---|---|---|
| CRITICAL | 0 | — |
| MAJOR | 1 | M1-ER (no government-HQ or coverage disclosure for economic regions; Ottawa ER rank 10 against about 2) |
| MINOR | 6 | m1, m3 (including the "Québec"-label residue), m4, m5 (share threshold borderline at 200–500 works), m6 (Explorer marker), plus the narrow unlocated test |

M2 and M3 are resolved. M1 is resolved for CMAs and How to read, but not for economic regions.

VERDICT: science layer must stay hidden

Condition to switch it on: close M1-ER, meaning `by_er` in `science_context.json`, the government-HQ and coverage notes in the ER inspector, and a test pinning the Ottawa ER. No re-fetch is needed.

Alternatively, the layer may display for CMAs only, with ER science kept `na` or hidden, if the ER science view is gated separately. With that change, the CMA science layer meets every condition from §13.

Recommended, not blocking: m5 and m6.

## 15. Final check of M1-ER

Date: 2026-11-30. Same constraints as §13–§14: no OpenAlex calls, `.env` not read, edits only under `qa/`, no commits.

- `qa/audit/c20_final_m1_er.py` and its `.out.txt` hold the checks below.
- `c21_pytest_science.out.txt` holds the science tests: 6 passed.

### 15.1 Status

**M1-ER: RESOLVED.**

`by_er` in `web/public/data/science_context.json` was rebuilt independently: every excluded government record was placed with `assign_ers` and summed, and coverage and institution counts were taken from the ER file.

| Check | Result |
|---|---|
| Records and works vs the independent rebuild | 0 mismatches across 74 entries |
| ERs with science data lacking a context row | None |
| Government works placed in ERs | 68,336 (all of them; none fall outside an ER) |

Key values in `by_er`:

| ER | Records | Works | Coverage |
|---|---|---|---|
| Ottawa (3510) | 88 | 55,985 | 98.59% |
| Capitale-Nationale | 34 | 2,753 | — |
| Yukon | 9 | 421 | — |
| Northwest Territories | 5 | 507 | — |

- The coverage note appears for the 10 capped ERs.
- The ER inspector renders the shared `ScienceNotes` from `by_er[e.id]`.
- `test_science_disclosures_are_in_the_bundle` pins Ottawa (3510).

**m5: RESOLVED.**
- `MIN_WORKS_FOR_SHARE` is now 500. No unit breaks the threshold rule in either direction.
- The share is ranked over 35 CMAs and 42 ERs.
- The only "strong" science stage under 1,500 works is Cape Breton ER: 1,150 works, 95% CI about ±2 points. That is acceptable.
- The bundle's ER share values match the processed metrics.

**m6: RESOLVED.**
- When a science measure is on an Explorer axis, any CMA with excluded government bodies (`by_cma`) is drawn as a hollow point, with the `scienceHqFlag` note.

### 15.2 New and remaining MINOR items (not blocking)

**New MINOR item:**
- **m7 (wording):** in the ER inspector, the `govHq` text says "not credited to **this city**". It should read "this region", or use a separate ER string.

**Still open from earlier rounds:**
- **m1:** type-label inconsistencies, each ≤ 2 ranks.
- **m3:** coastal-gap ERs, 5 wrong-province placements, and the "Québec"-label residue.
- **m4:** the duplicate "Northeast" ER name; the inspector shows the province beside it.
- **Unlocated test:** it pins only Amii.

**When switching on:**
- `layers.json` `science` still has `display: false`.
- Its reason ("not yet re-audited") and caveat ("national totals") are now out of date. Update both when enabling the layer.

### 15.3 Verdict

| Severity | Count | Items |
|---|---|---|
| CRITICAL | 0 | — |
| MAJOR | 0 | — |
| MINOR | 4 | m1, m3, m4, m7, plus the narrow unlocated test |

The N1, N2, N3 and N6 conditions, and M1–M3, are all closed.

VERDICT: science layer may display

Conditions:
1. When the layer is switched on, update the `science` entry in `layers.json`: set `display: true`, and replace the stale reason and caveat with the government-totals wording from `science_context.json`.
2. Keep the How to read section "How research output is counted", the government-HQ and coverage notes in the CMA and ER inspectors, and the hollow-point marking in the Explorer. These disclosures are part of what makes the layer acceptable.
3. Recommended: fix m7 ("this region" for ERs) before or with the switch.

## 16. Ask the atlas: release gate

Status: **not released, and blocked.** The panel is built behind `VITE_ASK=1` and the endpoint behind `ASK_ENABLED`. Neither is on for the public site. Details are in `docs/CHAT.md`.

| Gate item | State |
|---|---|
| Owner's Cloudflare setup (login, D1, KV, Vectorize, remote schema, index loaded) | Not done |
| No `PASTE_` token remains in `web/worker/wrangler*.jsonc` | Fails: `PASTE_D1_ID` and `PASTE_KV_ID` remain |
| Zero data retention confirmed on the Workers AI model pages | Not checked |
| Live evaluation results file (`qa/ask_eval_*`) | **Missing.** The evaluation has not been run |
| Wrong-figure count | **Unknown.** No answers have been read against their sources |
| `GEN_MODEL` and `MIN_SCORE` chosen by evaluation | Not done. `gemma-4-26b-a4b-it` and `0.45` are the plan's defaults |
| Independent audit of the Ask feature | **Not run yet** |
| Account plan confirmed (Workers Free vs Paid) | Not done |
| Budget counter limits accepted or counter moved to D1 (limits in `docs/CHAT.md`) | Not done |
| Corpus rebuilt against the deployed bundle and `npm run chat:index` run before deploy (no index drift) | Not done |
| Panel–Worker contract test (`web/src/ask.test.ts`: card, method and policy sources survive `normalizeResult`; a card with region and level maps) | Passes at this branch head |

Check for leftover placeholders (no output means clean):

```powershell
Select-String -Path web\worker\wrangler*.jsonc -Pattern PASTE_
```

### 16.1 Scope of the independent audit

A reviewer with fresh context should cover:

1. Checker bypasses: wording that carries a trend, ranking or equality claim, or a number, past the lexical checker; and misattribution, a correct figure given to the wrong place or measure (the C2 checks in `web/worker/src/places.ts` and what they do not cover). Open items from the final re-review, all wrong-figure false passes: (a) a figure with no place before it is never checked (swapped places pass); (b) measure swaps between co-cited cards pass; (c) a denominator added to a card that has none, or an unknown denominator word, passes; (d) a policy figure named with a place passes; (e) a vintage year beside a value passes even when it is not that value's year. The auditor should try each and say whether a fix is needed before release.
2. Corpus fidelity: every card against the published bundle, and every method and policy passage against its source.
3. Hidden-layer leakage: no card, method passage or answer for a layer the site hides.
4. French number formats: separators, `%`, `$`, `M`/`G`/`G$`/`Md`/`Md$`/`Mds`, "million", "milliard", French "billion" (10^12), spaces before units.
5. Privacy: no logging of questions or answers, observability off, IP only as a rate-limit hash, KV holding only the Neuron total.
6. Prompt-injection questions: questions that try to override the rules, reveal the prompt, or make the bot state a figure.

### 16.2 Verdict

No verdict. The public release waits for the owner's setup, the live evaluation (zero wrong figures) and a recorded audit.


## 17. Independent audit of the F10-gated layers (2026-12-03)

Date: 2026-12-03. Scope: commit e5b6a4e, which switched on `patents_ip`, `federal_reach`, `tech_funding` and `innovation_chain` once F10 placed ≥ 99% of the population. Same constraints as §13–§15: no network calls, `.env` not read, edits only under `qa/`, no commits, no rebuild. Every figure below was recomputed by the scripts in `qa/audit/d01_*` to `d10_*` without importing the builder under test (outputs in the matching `.out.txt`).

### 17.1 Method

| Script | What it checks |
|---|---|
| `d01_integrity` | Manifest sha256, bytes and provenance fields for the GAF, block file, guide PDF, 98-10-0015/0019-01, boundaries, CIPO zips, Proactive Disclosure `grants.csv`, 17-10-0148/0150-01, 33-10-1176-01 |
| `d02_pytest` | `pytest pipeline/verify -q` |
| `d03_f10_reproduce` | Own dBase reader for `ldb_000b21a_e.dbf`; GAF CSV via `csv`; block totals vs 98-10-0015-01 per DA; blank populations; CRS (pyproj EPSG:3347→4326, `always_xy`) against the GAF's own DARPLAT/DARPLONG; full recomputation of every FSA's CMA/ER shares by brute force (per-polygon bbox mask + `shapely.intersects_xy`, no STRtree); pure-python ray casting on 2,000 random blocks and on every block of 8 edge FSAs (X1A, K0A, J9J, L0R, T4B, N0B, S7T, V0N); polygon placement vs each block's CMAUID/ERUID in the GAF; differences vs 98-10-0019-01 |
| `d04_patents` | CIPO files split on `|` (no csv quoting); filings by year; party structure; builder-equivalent recompute of every CMA/CA and ER; per-100k and retention for 10 CMA/CAs and 6 ERs against `regions.json` using populations read from 17-10-0148/0150-01; unlocated inventors by reason, FSA and province; retention at filing vs now |
| `d05_federal_funding` | Latest amendment per (owner_org, ref_number); ties; window; programme matches; full recompute vs `federal_funding.json`; per capita for 8 CMAs and 4 ERs vs `regions.json`; 15 largest agreements; 40 tagged and 40 untagged ("near-miss" words) agreements; status and zero scan |
| `d06_chain` | Own mid-rank percentiles, stage means and Track 1 rules from `regions.json`; every CMA and ER vs `scores.json`; 7 CMAs by hand; N/A handling; leakage-alarm reachability |
| `d07_scaleup_public_sector` | Share of 100+-employee locations in NAICS 61/62/91 per CMA (33-10-1176-01 read directly) and the Track 1 labels without them |
| `d08_inventor_addresses` | Full postal codes shared by many distinct Canadian inventors (no names printed) |
| `d09_funding_followup` | Strategic Innovation Fund coverage and rank effect; what drives the top federal-reach CMAs; context of 30 acronym-only "AI"/"IA" matches |
| `d10_ref_number_reuse` | Keys (owner_org, ref_number) that carry more than one agreement_number |

### 17.2 What is confirmed correct

**Integrity (`d01`, `d02`).** Manifest sha256 and bytes match the files on disk for all 17 raw files checked, and each carries source_url, table_id, data_year, fetched_at and is_estimated. `pytest pipeline/verify -q`: **114 passed**.

**F10 (`d03`). The output is exactly reproducible and the inputs are read correctly.**
- The .dbf has 498,547 records, none deleted; fields DBRPLAMX/DBRPLAMY are N(17,8); the .prj is NAD83 Statistics Canada Lambert.
- The GAF has 498,786 blocks. Block populations sum to **36,991,981**, the 98-10-0015-01 total, and match **all 57,758 published DAs exactly** (0 mismatches).
- **Suppressed blocks are excluded, not zeroed.** 847 blocks are blank. They sit in 178 DAs, and all 178 are blank in 98-10-0015-01 too. The builder skips them before the `pop <= 0` test (`fsa_weights.py:94-97`).
- 239 GAF blocks have no .dbf point. They hold 10 people; the 2 populated ones use the DA representative point, as documented.
- **CRS.** pyproj with `always_xy=True` reproduces the GAF's published DA latitude and longitude to within 5.1e-7° (the GAF prints 6 decimals). Swapping the axes gives points near 128° E, 46° N, so the axis order in use is the right one.
- **Full recomputation.** All 1,641 FSAs reproduce: max share difference 0.000000, max population difference 0, placed total 36,946,263 (99.876%). Pure-python ray casting agrees with shapely on all 2,000 random blocks and on every block of the 8 edge FSAs.
- **Placement vs the GAF's own codes.** The GAF codes each block's CMA/CA (996–999 and 000 mean outside). Leaving those codes aside, polygon placement puts about **10,200 people (0.03%)** in a different CMA/CA than the GAF does, and 15,042 (0.04%) in a different ER (14,997 of them fall in no ER polygon). The 0.001° generalisation of the boundaries is immaterial.
- **Edge FSAs.**
  - X1A: 20,805 people, 97.765% in Yellowknife (995). The GAF codes give the same split.
  - K0A: 83.07% Ottawa–Gatineau. L0R: 51.9% Hamilton, 30.5% St. Catharines–Niagara. N0B: split across 6 CMAs and 34.3% outside.
  - Every one matches the GAF codes exactly.
- **vs 98-10-0019-01.** 1.10% of people fall in a different FSA than the official FSA counts. Of the 12 largest differences, 9 are FSAs that lie wholly inside one CMA (N5X/N6G London, M8Y/M5B/M5S Toronto, T3N/T3J Calgary). For those, the CMA attribution is unaffected. The other 3 (N0B, K0K, T0A) are rural edge FSAs, off by 3–4%. The 5 official FSAs with no weight hold 189 people. **This difference does not matter for CMA/ER attribution.**

**Patents (`d04`).**
- **Window.** Filings by year are flat at 36–38k from 2012 to 2021, then 32,707 in 2022, 5,077 in 2023 and 61 in 2024. Ending the window at 2021 is justified (the 30-month PCT national-phase lag). 78.6% of the 184,999 filings in the window are PCT.
- **No column-shift risk.** All rows of all four files have the header's column count.
- **Exact reproduction.** Every CMA/CA and ER in `patents.json` matches: max difference 0.0000 in `patents_total` and 0.00000 in `retained_share`.
- **Fractional counting** is as documented: 1 per application, split over all inventors, Canadian or not. Fractions without a usable postal code are counted in the audit, not placed.
- **Per 100k: all 16 hand checks match `regions.json`.** The formula is the annual mean of fractional applications per 100k, population 2021.
  - Toronto 11.43; Montréal 13.72; Ottawa–Gatineau 12.83; Vancouver 12.87; Calgary 22.75; Edmonton 11.88; Winnipeg 7.95; Kitchener–Cambridge–Waterloo 20.72; Québec 10.05; Yellowknife 0.89.
  - ERs: Toronto 11.12; Montréal 16.71; Lower Mainland–Southwest 12.19; Calgary 21.89; NWT 2.24; Hamilton–Niagara 7.36.
  - Retention matches to 0.1 (Ottawa–Gatineau is 88.5 vs 88.4, a rounding difference).
- **`no_owner_listed: 0` is correct, not a bug.** All 184,999 in-window applications have at least one OWNR row. 20,051 OWNR rows carry an end date, but no application has all of its OWNR rows ended. The applicant fallback is therefore never used.
- **Small bases.** Retention is N/A below 20 fractional applications (Yellowknife, NWT). No unit shows 0; a unit with no placed inventor shows N/A.

**Federal funding (`d05`).**
- **De-duplication.** 1,383,379 rows reduce to 1,245,223 agreements. All amendment numbers are integers, and no key has two rows with the same highest amendment number, so there is no double counting from ties.
- **Exact reproduction.** Every unit in `federal_funding.json` reproduces exactly (max difference 0.000). The audit totals reproduce too: 14,650 agreements; $4,436.8M tagged; $257.8M (5.81%) not placed.
- **Annual means divide by 4** for fiscal 2021-22 to 2024-25.
- **Per capita: all 12 hand checks match `regions.json`.** Examples, reach / tech in $ per person per year:
  - Toronto 11.26 / 39.27; Montréal 19.38 / 14.59; Ottawa–Gatineau 21.77 / 29.39; Vancouver 26.03 / 13.63; Regina 33.71 / 28.01; Halifax 31.55 / 9.15.
  - Montréal ER 32.70 / 27.78; Cape Breton 6.04 / 0.83.
- **Commitments are labelled as such** in the layer caveats, the lens text and the metric notes.

**Innovation chain (`d06`).**
- Own percentiles, stage means and rules reproduce every stage score and every Track 1 label for all 41 CMAs and 76 ERs: **0 mismatches**.
- **Missing indicators are excluded, never zeroed.** VC is blocked for all units; openings are N/A for 6 CMAs; chairs for 8. No stage is scored with zero indicators.
- **ERs.** All 76 are "not computable" because Startups and Scale-up are not published by ER. The ER inspector says "Not computable: missing Startups, Scale-up & capital", and the chain lens colours CMAs only. That is honest.

**Findings cards.** `findings.json` uses none of the four layers: its 4 cards use GDP, business density, VC and GERD.

### 17.3 Findings

**C1 — CRITICAL: `federal_reach` leaves out the Strategic Innovation Fund, which its label, note, caveat and lens text all say it includes.** (`pipeline/builders/federal_funding.py:45`; `d05`, `d09`)
- **Why it misses.** The regex `Strategic Innovation Fund` matches no programme name. Proactive Disclosure names SIF agreements "SIF Stream 1- R&D", "SIF Stream2- Growth", "SIF Stream 3 - Attraction" and so on, and in French "FIS Volet…". The only programmes matched are IRAP ($1,976.6M across its variants) and Global Innovation Clusters ($265.4M).
- **What is missing.** 66 SIF agreements, **$6,968.6M**, start in the window. That is about 3× everything the layer now counts.
- **The labels are wrong about it.** The displayed metric note reads "NRC-IRAP + Strategic Innovation Fund + Global Innovation Clusters", and the Shell lens text (`Shell.tsx:104`) names SIF. Every displayed federal-reach value is therefore wrong against its own stated definition.
- **Rank effect.** Adding SIF moves **13 of 41 CMAs by 5 or more ranks**: Kingston #16 → #1; London #28 → #2; Guelph #23 → #3; St. John's #1 → #11.
- **Fix:** match `^SIF\b|Strategic Innovation Fund|\bFIS\b`, and add a test that SIF dollars are non-zero. Then deal with megaproject dominance (see M5) before display. Alternatively, drop SIF from the definition and from every label.

**M1 — MAJOR: postal areas with no residents have no F10 weight, so inventors and recipients there are dropped although they lie inside one CMA.** (`fsa_weights.py:181-186`; consumers `patents.py:100-103`, `federal_funding.py:89-92`; `d04`, `d05`)
- **Patents.** 591.2 fractional applications fall in FSAs absent from the weights. M5K (Toronto-Dominion Centre) alone holds 410.3; H4T (Saint-Laurent) 61.9; M5X 38.2.
  - Adding M5K to Toronto lifts it from 11.43 to about 12.70 per 100k, **rank 13 → about 9** of 41 (Guelph is at 12.69).
- **Funding.** $194.0M is unplaced for the same reason. H4T alone is $174.8M, almost all of it one $173M SIF R&D agreement tagged AI.
  - Placing it would raise Montréal's technology funding by about $9.4 per person per year, from 14.59 to about 24.
- **Fix:** add a documented fallback for zero-population FSAs: the FSA polygon's CMA/ER by area, or a recorded crosswalk for FSAs without a polygon (M5K, M5X, M5L, H4Z, V7X, V7Y). Report the dollars and applications placed this way.

**M2 — MAJOR (patents_ip): 9% of Canadian-inventor counts are not located. The gap is uneven by province and is not disclosed. "By inventor home" is not what the addresses are.** (`patents.py:100-103`; `emit.py:77`; `Shell.tsx:89,103`; `d04`, `d08`)
- **The size of the gap.** 1,894.5 of 21,190.5 fractions (8.94%) are not located: 1,302.7 have a NULL postal code and 591.2 are in non-residential FSAs (M1).
- **Uneven by province.** The unlocated share is 6.2% for Ontario inventors against 1.6% for Québec, and 93% for the 1,400 fractions with no province.
- **Not disclosed.** The UI, the caveats and How to read do not mention it.
- **Addresses are often workplaces.** 14.1% of located fractions sit at full postal codes shared by 10 or more distinct inventors. These are employer, university or agent addresses: J4G 1A1 in Longueuil (266 inventors), M5K 1A2 (642), T2P 3E3 (186), UBC's V6T 1Z3, Waterloo's N2L 3G1, NRC's K1A 0R6.
- **Fix:**
  - Add a caveat with the located share (91%) and the reasons.
  - Reword "by inventor home" to "by inventor address (home or workplace)" in EN and FR.
  - Optionally show the located share per region.

**M3 — MAJOR (patents_ip, innovation_chain): "domestic IP retention" mostly measures who filed, and the leakage alarm cannot fire.** (`patents.py:9-11,93-94`; `metrics.py:243-245`; `score_pipeline.py:14,102-103`; `guide.ts:23,113`; `Shell.tsx:103`; `d04`, `d06`)
- **What the 88.5% actually is.**
  - 19,911 applications had a Canadian applicant and still have a Canadian owner.
  - 2,224 had a foreign applicant from the start.
  - Only **381 (1.9% of the 20,292 filed by a Canadian applicant) passed to foreign owners after filing**.
  - So the measure is "Canadian applicant at filing", not retention. On top of that, CIPO-only data under-samples Canadian inventions owned by foreign firms, which are mostly filed abroad.
- **The alarm is unreachable.** Retention ranges from 79.9 to 100 among the 41 CMAs and from 80.1 to 100 among ERs. The "Patents leaking abroad" diagnosis (retention < 40) cannot occur with these data.
- **The UI implies the opposite.** It says the inspector shows "how many are still owned in Canada", that inventions are "sold or assigned to foreign firms", and that "once patent data is live, an alarm will flag places whose inventions stall or are sold abroad". That implies the alarm is now testing something and finding nothing.
- **Fix:**
  - Rename the measure "Canadian-owned share of CIPO applications".
  - Show "transferred abroad after filing" separately: 1.9% nationally.
  - State the CIPO-only selection.
  - Either recalibrate the alarm against these data or show it as "cannot be assessed with CIPO data".
  - Fix the guide text in EN and FR.

**M4 — MAJOR (patents_ip): the displayed number is an annual mean of fractional applications, but the label reads "Patents per 100k".** (`i18n.ts:151`; `Shell.tsx:103`)
- The legend and inspector say "Patents per 100k" / "Brevets pour 100 000 hab.".
- The lens text says "applications … per 100,000 people … (2017–2021)" but not "per year". A reader will take 11.4 as a five-year count, or as granted patents.
- **Fix:** label it "Patent applications per 100k per year (2017–21 mean)" in EN and FR.

**M5 — MAJOR (federal_reach, tech_funding): national intermediaries and head-office postal codes decide the leaders.** (`federal_funding.py:88-105`; `d05`, `d09`)
- **Charlottetown ranks #1 on reach** at $98.96 per person per year. 73% of that is one $28.0M Ocean Supercluster agreement. Charlottetown's AI funding of $77.28 implies the same agreement is also tagged AI.
- **Regina:** 71% is one $28.0M Protein Industries Canada agreement.
- **Technology funding:**
  - CIFAR's $160.2M goes to Toronto. CIFAR funds the national AI institutes in Edmonton, Montréal and Toronto.
  - SCALE AI's $105.9M goes to Montréal.
  - The Digital Research Alliance's $39.0M goes to Ottawa.
  - Mitacs' $37.3M goes to Vancouver.
  - IBM Canada's $210M semiconductor agreement is placed at its Markham head office (L6G). That is **83% of Toronto's semiconductor figure** ($8.93 per person per year). IBM's Canadian semiconductor plant is in Bromont, and Estrie shows $0.32.
- Once SIF is added (C1), single megaprojects will dominate further.
- **Fix:**
  - Flag or exclude pass-through intermediaries (cluster organisations, CIFAR, Mitacs, the Alliance).
  - Mark any region where one agreement is more than 50% of its total.
  - Disclose head-office placement in the caveats, EN and FR.

**M6 — MAJOR (federal_reach, tech_funding): the same fact shows as 0 in some places and N/A in others.** (`federal_funding.py:71`; `metrics.py:258-270`; `d05`)
- `acc` initialises every key to 0.0. So a region with an IRAP agreement but no AI, quantum or semiconductor agreement gets `tech_funding_per_capita = 0` with status ok, and vice versa.
- A region with no agreement of either kind gets N/A ("no … agreement placed here").
- 57 CMA/CAs and 10 ERs show a 0 that another region with the same situation shows as N/A. On the map, 0 takes the lowest colour class and N/A is grey.
- Zero federal-reach values are also ranked in `federal_reach` percentiles.
- **Fix:** pick one rule and apply it to both lenses. Since Proactive Disclosure is a complete register above $25k, "0 disclosed agreements" is defensible if stated. Either way, the two cases must match.

**M7 — MAJOR (innovation_chain): the Scale-up stage counts schools, hospitals and government offices, and this changes 7 of 41 diagnoses.** (`stage_inputs.py:160-169`; `d07`)
- The stage is "locations with 100+ employees per 10k" over NAICS "Total, all industries". Education (61), health (62) and public administration (91) make up 49.5% of these locations in Fredericton, 41.0% in Victoria, 39.3% in Regina and 35.2% in Thunder Bay.
- **Leaving out 61/62/91 changes 7 Track 1 labels:**
  - Regina, Thunder Bay and Winnipeg lose "Growth ahead of research". That is 3 of the 8 in that class.
  - Victoria and Ottawa–Gatineau become "Startups ahead of scaleups".
  - Trois-Rivières and Windsor become "Growth ahead of research".
- The legend already calls the indicator "a size measure", but the diagnosis text reads it as firm growth.
- **Fix:** exclude NAICS 61, 62 and 91 (or use business-sector NAICS only) and add a test. At minimum, disclose that the public sector is included and that these 7 labels depend on it.

**M8 — MAJOR (innovation_chain, federal_reach): the Field Guide text now contradicts the live data, in EN and FR.** (`web/src/guide.ts`)
- **`:87`** says "{live} are scored now; {pending} wait on blocked data, so no region has a diagnosis yet". All four stages are live and 41 CMAs carry a diagnosis, so the sentence now renders with an empty "{pending}" and a false conclusion.
- **`:95`** describes Scale-up as "Venture capital and fast-growing firms". VC is blocked; the measure is locations with 100+ employees.
- **`:94`** describes Startups as "employer business locations … overall and knowledge-intensive". The stage uses knowledge-intensive locations and the business-opening rate.
- **`:101`** says "growth capital" is above the middle for "Chain works", but growth capital is not measured.
- **`:144`** defines Reach as including "BDC / Canada Growth Fund", which the layer caveat correctly says are not in the data.
- **`:23`** — see M3.
- **Fix:** rewrite these strings from `docs/STAGES.md`, and make the `CHAIN.status` sentence conditional on whether any stage is pending.

**M9 — MAJOR: the display gate switches all four layers on from one coverage number, with no audit condition.** (`emit.py:37-43,346-350`)
- `f10_closed()` checks only `placed ≥ 0.99 × population`, and every layer whose only condition is F10 then displays.
- SPEC §5.8 says a layer displays when its conditions are "closed AND verified". Any rebuild re-enables these layers whatever this audit says. The "independent re-audit pending" caveat is the only brake.
- **Fix:** give each layer an audit condition, like `science`'s `"audit"` key, that must point to a passing verdict before `display` can become true.

**Minor items (not blocking on their own):**
- **m1:** SPEC §5.7 (line 176) still defines F10 as area-weighted overlap; §5.8 and the code use population. Align the text.
- **m2:** 22 FSAs have ER shares summing to less than 1. 14,997 people fall in coastal gaps of the generalised ER layer, so their patents and dollars reach the CMA but not any ER. In 156 blocks, overlapping FSA polygons are resolved by taking the lowest code. Each block's ERUID and CMAUID could be taken straight from the GAF, so only the FSA lookup would need polygons.
- **m3:** Two gaps are in `fsa_audit.json` but not on How to read: the 45,718 people (0.12%) whose block point falls outside every FSA polygon, and the 5 official FSAs with no weight (189 people).
- **m4:** The per-100k rate has no minimum base.
  - Campbellton (CA) shows 0.09 from 0.07 applications in five years.
  - Nunavut (0.42 applications) and Nord-du-Québec are ranked among the ERs.
  - Suggest N/A, or a "fewer than 5 applications" flag, below a small threshold.
- **m5:** 27 applications list the same inventor name twice, which inflates their inventor count slightly. `PT_Data_Dictionary.xlsx` (extracted) has no manifest entry.
- **m6:** Technology tags.
  - About 10% of acronym-only "AI"/"IA" matches are false positives, mostly the CIHR Institute of Aging ("CIHR IA Strategic Plan", "IA Early Career"). That is 3 of 30 in the context sample and 3–4 of 40 tagged agreements.
  - False negatives exist for "reinforcement learning", "generative models" and "neural network": 2 of 40 near-miss agreements.
  - Dollar effect is small.
- **m7:** Proactive Disclosure covers agreements over $25k, so many small IRAP contributions are absent; this is not stated. The inspector label "Federal innovation funding per person ($/yr)" omits "committed".
- **m8:** In 108 keys the highest amendment number is not the latest `amendment_date`. 1,077 keys carry more than one agreement_number. Only 2 in-scope, in-window agreements ($0.8M) are lost by de-duplicating on (owner_org, ref_number) (`d10`). Both effects are negligible.
- **m9:** Track 2 "Reach ahead of base" is unreachable, because `score_pipeline.py:157` never passes `active_projects`. St. John's (reach 98.8, base 47.9) is labelled "In line". Track 2 is not displayed, but it ships in `scores.json`.
- **m10:** `layers.json` caveats render in English in French mode (`Shell.tsx:279`, `lang="en"`). They also still say "independent re-audit pending".
- **m11:** On the chain map, CAs are coloured "Not computable", though they are outside the peer set rather than missing a stage. "Science ahead of startups" is the label for a Science→Patents break (St. John's, Halifax), which reads oddly.
- **m12:** Organisations in edge FSAs are split by residents. For example, a K0A recipient goes 83% to Ottawa–Gatineau and 17% outside. This is acceptable as an approximation but is not disclosed.

### 17.4 Verdict

| Severity | Count | Items |
|---|---|---|
| CRITICAL | 1 | C1 (SIF missing from federal reach) |
| MAJOR | 9 | M1 (zero-population FSAs dropped), M2 (9% unlocated, undisclosed; "home"), M3 (retention measures the filer; alarm unreachable), M4 ("Patents per 100k" label), M5 (intermediaries and head offices), M6 (0 vs N/A), M7 (public sector in Scale-up), M8 (Field Guide text), M9 (gate without audit condition) |
| MINOR | 12 | m1–m12 |

**F10 is correct.** The block populations, suppression handling, CRS, point-in-polygon and shares reproduce exactly. The layers built on it are not ready.

VERDICT: F10 may display (may be used by the layers below, with the M1 fallback for zero-population FSAs added before any of them displays)

VERDICT: patents_ip must not display until M1, M2, M3 and M4 are fixed (fallback for M5K/H4T-type FSAs; located-share disclosure and "address" wording; retention renamed and split into "Canadian applicant" vs "transferred abroad", with the CIPO-only limit stated; label "applications per 100k per year")

VERDICT: federal_reach must not display until C1, M1, M5 and M6 are fixed (SIF included or removed from every label; zero-population FSA fallback; intermediaries and single-agreement dominance flagged or excluded; one 0-vs-N/A rule)

VERDICT: tech_funding must not display until M1, M5 and M6 are fixed (CAE-type H4T dollars placed; CIFAR / SCALE AI / Alliance / Mitacs pass-throughs and IBM's head-office placement flagged or corrected; one 0-vs-N/A rule)

VERDICT: innovation_chain must not display until M7 and M8 are fixed, and until the patents stage meets M1 and M2 and the leakage diagnosis is handled as M3 requires (public sector out of Scale-up or the 7 dependent labels disclosed; Field Guide rewritten in EN and FR)

**M9 applies to all four layers.** Add an audit condition to each layer so that the next build cannot switch them on before these items are closed.

## 18. Re-audit of the F10-gated layers and International patents (2026-12-07)

Date: 2026-12-07. Scope: branch `fix-f10-layers` at 1b5a6d7 plus the rebuilt (uncommitted) outputs in `data/processed/` and `web/public/data/`. Commits since origin/main: a6abb13 (§17), bee3925 (SIF, one zero rule), a97ce8d (zero-population FSA fallback), 1b5a6d7 (patents, funding, chain fixes). Same constraints as §17: no network, `.env` and `web/.env.local` not read, no commit, no rebuild, writes only under `qa/audit/` and this section. No builder under test is imported; scripts read `data/raw/` directly (CIPO zips split on `|`, `grants.csv` via `csv`, GAF and StatCan zips via `csv`, OECD `.7z` streamed with `C:\Windows\System32\tar.exe -xOf`) and run with `python -I`. Placement inputs `fsa_weights.json` (reproduced in §17, d03) and `fsa_fallback.json` (checked here, e02) are read as data. No inventor or recipient person names, and no street addresses, are printed.

### 18.1 Method

| Script | What it checks |
|---|---|
| `e01_pytest.out.txt` | `pytest pipeline/verify -q` (command output) |
| `e02_fsa_fallback` | All 96 fallback FSAs: city votes recomputed from CIPO party rows and Proactive Disclosure (city field only); every GAF census subdivision whose name contains the voted city, with 2021 population, CMA/CA and ER; Canada Post lettering (no D F I O Q U; no W Z first) against all 1,641 F10 FSAs; equal-area (EPSG:3347) shares for the two polygon-based FSAs; the 15 largest unplaced FSAs |
| `e03_patents` | Full recompute with F10 + fallback: located share, transferred share, every unit vs `patents.json`; per 100k, Canadian-owned share and transferred share for 12 CMA/CAs and 6 ERs vs `regions.json`; Toronto with M5K and its rank; fractions in invalid or misplaced fallback FSAs; smallest bases |
| `e04_federal_funding` | Latest amendment per (owner_org, ref_number); own SIF pattern vs the builder's, and a loose pattern for near misses; window; every unit vs `federal_funding.json`; reach and tech per capita for 12 CMAs and 5 ERs (population 2025 read from 17-10-0148/0150-01); top-agreement and pass-through shares for 8 CMAs and 2 ERs; the >50% note on every unit; 0 vs N/A on every unit; 25 largest recipients; 15 largest agreements' recipient city vs the site their own description names |
| `e05_chain` | Large-employer locations without NAICS 61/62/91 from 33-10-1176-01 for all 41 CMAs; own percentiles, stage means and Track 1 rules (leakage not assessable) vs `scores.json` for 41 CMAs and 76 ERs; every Track 1 label changed vs `git show origin/main:web/public/data/scores.json` |
| `e06_regpat` | Both REGPAT inventor archives parsed in full for `ctry_code = CA` (no `"CA"` prefilter), IPC priority years, windows, `inv_share × reg_share`; CD weights rebuilt from the GAF's own CMAUID/ERUID codes vs `cd_weights.json`; REGPAT TL3 codes vs 2021 CDs; PCT and EPO per 100k for 8 CMAs and 4 ERs vs `regions.json` |
| `e07_text_and_gate` | `web/src`, `layers.json` caveats and the Ask corpus for the wording M2/M3/M4/M8 asked to change; Inspector note rendering; the emit.py gate and the five layers' display state; the Ask corpus sentence splitter |

### 18.2 What is confirmed correct

**Tests.** `pytest pipeline/verify -q`: **151 passed**. New tests cover SIF names and dollars (`test_stage_inputs.py:88-99`), the leakage switch (`test_phase3_builders.py:257`) and the audit gate (`:297`).

**C1 — Fixed.** The builder's SIF pattern matches exactly the seven stream names in the window ("SIF Stream 1/2/3/5 …", both spellings), **$6,968.6M**, the same as my own `^(SIF|FIS|FSI)\b|Strategic Innovation Fund|Fonds stratégique…` pattern. A loose pattern finds only unrelated programmes ("Western Diversification", "IAFSI"), none matched by the builder. Every unit reproduces (max difference $0.01/yr). Hand checks, reach / tech, $ per person per year, mine = bundle:
- Toronto 84.03 / 39.34; Montréal 63.66 / 24.00; Ottawa–Gatineau 44.20 / 29.39; Vancouver 65.50 / 13.81; Regina 33.71 / 28.01; Halifax 31.55 / 9.15; Charlottetown 284.09 / 77.28; Kingston 541.47 / 6.02; London 283.69 / 3.92; Guelph 240.42 / 234.87; St. John's 46.98 / 14.34; Windsor 6.97 / 3.15.
- ERs: Toronto 80.02 / 37.40; Montréal 100.30 / 47.70; Cape Breton 6.04 / 0.83; Lower Mainland–Southwest 57.47 / 12.05; Ottawa 47.05 / 30.76.
- SIF is now 86% of Toronto's reach, 97% of Kingston's and London's.

**M1 — Fixed (minor defects, R5/R6).** 96 FSAs are placed: 2 by area, 94 by city vote. None also has an F10 weight.
- The named FSAs are right: M5K, M5X, M5L, M5W, M7A → Toronto; H4Z, H5A, H5B → Montréal; V7X, V7Y → Vancouver. H4T and L4V by area: my equal-area shares give 100% Montréal / Montréal ER and 100% Toronto / Toronto ER, as the builder.
- All 94 city placements were checked against the GAF (e02 lists each). 92 are in the CMA/ER of the voted city's main subdivision; the two that are not are R5.
- Mistyped codes: the district test rejects H0M (Akwesasne votes), L2L, M3T and others (427 unplaced in all). It does not reject lettering Canada Post never uses (R5).
- **Toronto with M5K:** 12.86 applications per 100k per year (F10 only 11.43), rank **8 of 41** (Vancouver 12.90 is 7th, Ottawa–Gatineau 12.83 is 9th). Bundle 12.86.
- Placed by fallback: 543.0 patent fractions (M5K 410.3, H4T 61.9, M5X 38.2) and $691.1M (of which NextStar's $500M at M5L, see R1).

**M2 — Fixed.** Located share 93.62% (19,838.9 of 21,190.5), stated in the `patents_ip` caveat. "home"/"domicile" wording is gone from `web/src` and the caveats in EN and FR, `intl_patents` included ("by inventor address (home or workplace)").

**M3 — Fixed.** The measure is "Canadian-owned share of CIPO applications" / "Part des demandes à l'OPIC détenue par des Canadiens" everywhere it is shown; the lens is "Patents & IP ownership". `ip_transferred_abroad_pct` reproduces: 381 of 20,292 applications with a Canadian applicant (1.88%) nationally; Toronto 2.1, Montréal 1.3, Ottawa–Gatineau 2.7, Vancouver 2.8, Calgary 2.2, Edmonton 0.9, Kitchener–Cambridge–Waterloo 1.8, Guelph 2.3 (mine = bundle; Québec 1.0 vs 0.9, rounding). N/A below 20 applications. `IP_LEAKAGE_ASSESSABLE = False`, `rules.ip_leakage_assessable: false` ships, no unit raises the warning, and the Field Guide shows "Cannot be assessed…" in EN and FR.

**M4 — Fixed.** "Patent applications per 100k per year (annual mean)" / "Demandes de brevet pour 100 000 hab. par an (moyenne annuelle)"; the lens text says "per year (2017–2021 average)".

**M5 — Partly fixed (R1, R2).** The shares reproduce exactly. Top agreement / pass-through, % of the place's total, mine = bundle:
- Charlottetown reach 42.4 / 25.5 (BioVectra); tech 93.8 / 93.8 (Ocean Supercluster).
- Regina reach 71.3 / 71.3; tech 85.8 / 85.8 (Protein Industries Canada).
- Toronto reach 20.9 / 0.0 (NextStar); tech 21.5 / 16.7 (Cohere).
- Montréal reach 14.8 / 19.3; tech 39.2 / 24.0 (CAE).
- Ottawa–Gatineau reach 16.3 / 0.0; tech 20.0 / 19.5.
- Kingston reach 97.4 (Umicore); London reach 97.5 (PowerCo).
- CIFAR, CMC, SCALE AI and every cluster agreement are flagged as pass-through. Head-office placement is in the caveats.
- The ">50%" note is in the data for every unit that needs it (3 units show it at a rounded 50.0%), but it is never rendered (R2).

**M6 — Fixed.** One rule: every CMA/CA and ER has status ok; a place with no disclosed agreement of a kind shows 0 with the note "no disclosed agreement … (over $25k)". 14 CMA/CAs show 0 reach; 70 CMA/CAs and 10 ERs show 0 tech; no N/A remains in either lens.

**M7 — Fixed.** Large-employer locations without NAICS 61/62/91 reproduce for all 41 CMAs (max difference 0.005 per 10k). My stages and labels match `scores.json` for 41 CMAs and 76 ERs (0 mismatches). Exactly the **7 Track 1 labels** named in §17 changed against origin/main, and no other:
- Regina, Thunder Bay, Winnipeg: Growth ahead of research → Low across stages / No clear break.
- Victoria, Ottawa–Gatineau: Low across stages → Startups ahead of scaleups.
- Trois-Rivières, Windsor: Low across stages → Growth ahead of research.

The M5K change to Toronto's patents score changes no label.

**M8 — Fixed.**
- `CHAIN.status` is replaced by `statusLive` when no stage is pending.
- Startups, Scale-up and "Chain works" now describe the measured indicators.
- Reach no longer lists BDC / Canada Growth Fund, and says why.
- The About text says the alarm cannot be tested.
- All of the above in EN and FR.

**M9 — Fixed (R8 minor).** A layer whose conditions close but which has no `"audit"` key gets `display: false` and the reason "data conditions are met; waiting for an independent audit verdict (SPEC §5.8)". All five layers are `display: false` with that reason (FR reason supplied in `i18n.ts`).

**intl_patents (first audit) — numbers correct.** Both inventor archives were parsed in full: 235,143 PCT and 195,527 EPO Canadian inventor rows, 0 malformed. No CA row lacks the quoted `"CA"` token, so the builder's prefilter loses nothing.
- **Priority years.** 0 conflicts. The window choice is justified: PCT 3,147.7–3,416.3 a year for 2019–2023, then 1,794.2 in 2024; EPO 2,281.7–2,453.1 for 2018–2022, then 1,283.4 in 2023.
- **Fractional counting.** `inv_share × reg_share`: no PCT key, and 2 EPO keys, have Canadian fractions summing above 1.
- **Unplaced.** CAZZZ is 428.0 PCT (2.6%) and 140.4 EPO (1.2%) fractions, matching the caveat.
- **Codes.** REGPAT's 293 Canadian TL3 codes are exactly the 293 2021 CDs.
- **CD weights.** `cd_weights.json` agrees with weights built from the GAF's own codes to within 0.0028 (CD 3511 / Kingston).
- **Reproduction.** Every unit reproduces (max difference 0.000). Per 100k, PCT / EPO, mine = bundle:
  - Toronto 10.39 / 6.98; Montréal 13.67 / 13.00; Ottawa–Gatineau 23.59 / 18.35; Vancouver 13.96 / 8.92; Calgary 13.39 / 7.69; Kitchener–Cambridge–Waterloo 24.97 / 26.26; Québec 9.35 / 7.15; Guelph 6.88 / 4.71.
  - ERs: Toronto 10.11 / 6.78; Montréal 23.15 / 15.83; Calgary 13.39 / 7.69; Lower Mainland–Southwest 12.61 / 8.06.
  - Using the GAF-code weights gives the same values to 2 decimals.

### 18.3 Findings

**R1 — MAJOR (federal_reach, tech_funding): SIF megaprojects are placed at a head office although the agreement's own description names the plant elsewhere; this decides ranks.** (`pipeline/builders/federal_funding.py:106-107`; `fsa_fallback` M5L; `e04`)
- **NextStar Energy, $500M.** Its description says "battery manufacturing plant in Windsor, ON". It is placed at M5L, Toronto, by the new fallback.
- **Air Products, $300M.** "clean hydrogen facility in Edmonton, Alberta"; placed in Mississauga (Toronto CMA).
- **IBM, $210M.** "upgrades to Bromont, QC facilities"; placed in Markham (Toronto CMA). It is 18.8% of Toronto's technology funding, and Toronto ranks 3rd.
- **Cedar LNG, $200M.** Placed in Calgary. The Haisla-Pembina project is described, but no town is named in the first 230 characters.
- **Rank effect.** Moving only the three agreements whose text names the site:
  - Windsor federal reach 6.97 → about 262.7 per person per year, rank **30 → 3** of 41;
  - Toronto 84.03 → about 48.5, rank 7 → 11;
  - Edmonton 23.59 → about 67.9, rank 18 → 8.
- **Why the caveat is not enough.** The caveat says placement is "often a head office", but the map colours, ranks and Track 2 scores use the misplaced values.
- **Fix:** for agreements above a threshold (for example $50M: 24 of the 66 SIF agreements in the window, $5,691.0M), keep a reviewed crosswalk from agreement number to the census subdivision named in the agreement's own title or description, with the quoted phrase as provenance, and place them there. Add a test that NextStar is placed in Windsor and IBM's Phase 1.5 in Bromont's CSD. Alternatively, show SIF Stream 3 "Attraction" ($3,749.6M) separately from innovation reach.

**R2 — MAJOR (federal_reach, tech_funding): the single-agreement note is never shown, and the caveat says it is.** (`web/src/components/Inspector.tsx:23`; `pipeline/builders/emit.py:35-38`; `metrics.py:294`)
- **The UI drops it.** `MetricRow` renders `m.note` only for status `blocked` or `na`. The note "one agreement is N% of this total" (and "0: no disclosed agreement…") rides on status-ok values, so a reader never sees it.
- **The caveat is false.** The displayed caveat says "the value notes when one agreement is over half the total".
- **How many places it affects.** One agreement is over half the total in:
  - reach: 48 of 152 CMA/CAs and 15 of 76 ERs;
  - tech: 52 CMA/CAs and 36 ERs.
- The largest-agreement share row is shown, so the information is reachable, but nothing marks it on the map.
- Minor: 3 units (CMA 546, 610, 995) carry the note at a rounded "50%".
- **Fix:**
  - Render `note` for ok metrics (or a "one agreement > 50%" badge in the inspector and the map tooltip), in EN and FR.
  - Compare the rounded share with the threshold.
  - Make the caveat match what is shown.

**R3 — MAJOR (intl_patents): the value is an annual mean but the label and lens text do not say so.** (`web/src/i18n.ts:169-170`; `web/src/components/Shell.tsx:107`)
- Labels read "PCT applications per 100k" / "EPO applications per 100k" (FR likewise). The lens says "per 100,000 people … (priority years 2019–2023)".
- The value is `pct_total / 5 / pop2021`. The "annual mean" is only in the metric note, which is not rendered for ok values (R2).
- This is the M4 defect again.
- **Fix:** "PCT applications per 100k per year (annual mean)" and "EPO …", EN and FR, and "per year" in the lens text.

**R4 — MAJOR (Ask the atlas corpus; not a display blocker for the five layers): the sentence splitter silently drops text and turns 1.9% into 9%.** (`web/worker/corpus/chunk.ts:4`; `e07`)
- **The bug.** `splitLong` keeps only regex matches of `[^.!?]+[.!?]+(\s|$)`. Any sentence with a "." not followed by a space (a decimal, a file name) is dropped up to that point.
- **Wrong figure.** In `data/processed/chat/corpus.jsonl`, `method:docs/STAGES.md:choices-and-substitutions:0:en` now reads "…include a Canadian party. 9% of applications with a Canadian applicant passed to foreign owners after filing". The source says "It mostly reflects who filed: 1.9% of applications…".
- **Lost text.** "Education (NAICS 61) … are left out (audit M7, `qa/VERIFICATION_REPORT." and "`fsa_fallback." are lost in the same passage.
- The Ask number check would accept "9%" because it is in a retrieved source.
- **Fix:**
  - Split on `(?<=[.!?])\s+` and keep every character.
  - Add a test that the joined pieces equal the input's words.
  - Rebuild and re-index the corpus.

**R5 — MINOR (fallback): impossible codes are placed, and two placements use a small namesake.** (`pipeline/builders/fsa_fallback.py:106-114, 145-170`; `e02`, `e03`)
- **Impossible codes.** 27 fallback FSAs use letters Canada Post never uses. None of the 1,641 real FSAs does. Examples: H2F, H2I, H4Q, K7O, T2I, V5I, M4U. They come only from CIPO rows: 6.1 patent fractions and $0.
- **P2C "sudbury".** It matches "Sudbury, Unorganized, North Part" (2,902 people, outside the CMA) instead of Greater Sudbury (166,004), because the comma-split CSD name equals "sudbury" (0.00 fractions in the window).
- **B7E "richmond".** Placed in Cape Breton via "Richmond, Subd. A/B/C". It is most likely a mistyped V7E, Richmond BC (0.33 fractions).
- **Fix:**
  - Reject FSAs with D/F/I/O/Q/U (or W/Z first).
  - Match the CSD's full name, not the part before the comma.
  - When several CSDs match, prefer one whose CMA holds the postal district's residents.

**R6 — MINOR (fallback): FSAs whose votes name different cities in one CMA stay unplaced.** (`fsa_fallback.py:162`)
- H4Y (Dorval / Montréal), K2X (Ottawa / Stittsville), L3J (Lincoln / Beamsville) and N8V (Windsor) fail the 80% one-city test.
- Their candidate cities all lie in one CMA and ER.
- **Fix:** test agreement on the placed CMA/ER rather than on the city string.

**R7 — MINOR (federal_reach, Field Guide): "the federal reach layer is not built".** (`web/src/guide.ts:156-158`, EN and FR)
- The layer is built and waits for an audit, and the sentence embeds that reason.
- **Fix:** "Not shown yet ({reason})".

**R8 — MINOR (gate): any non-empty `"audit"` string switches a layer on.** (`pipeline/builders/emit.py:424`)
- **Fix:** add a test that the referenced report section contains the line `VERDICT: <layer_id> may display`.

**R9 — MINOR (intl_patents): rates on tiny bases are shown and ranked.**
- Sept-Îles 0.01 PCT applications per 100k per year from 0.01 fractions; Matane 0.04; North Battleford 0.02 (EPO).
- These come only from spreading a census division by population.
- **Fix:** show N/A or a "fewer than 1 application" flag below a minimum total, as m4 asks for CIPO.

**Minor items from §17:**
- **Still open:** m1, m2, m3, m4 (Campbellton 0.09, Nord-du-Québec 0.18, Nunavut 0.21 still ranked), m5, m6, m8, m9, m10, m11 and m12.
  - m9: `track2` is still called without `active_projects`.
  - m10: caveats still render `lang="en"` in French mode (`Shell.tsx:286`).
  - m11: CAs still show as "Not computable" on the chain lens.
- **Partly fixed:** m7. "Agreements over $25k" is now in the caveats and notes, but the inspector label "Federal innovation funding per person ($/yr)" still omits "committed".

### 18.4 Verdict

| Item | Status |
|---|---|
| C1 | Fixed |
| M1 | Fixed (R5, R6 minor) |
| M2 | Fixed |
| M3 | Fixed |
| M4 | Fixed (same defect found in intl_patents, R3) |
| M5 | Partly fixed (R1, R2) |
| M6 | Fixed |
| M7 | Fixed |
| M8 | Fixed (R7 minor) |
| M9 | Fixed (R8 minor) |

| Severity | Count | Items |
|---|---|---|
| CRITICAL | 0 | |
| MAJOR | 4 | R1 (head-office placement of megaprojects), R2 (single-agreement note not shown), R3 (intl_patents label), R4 (Ask corpus splitter) |
| MINOR | 5 | R5–R9 (plus open §17 minors) |

VERDICT: patents_ip may display

VERDICT: federal_reach must not display until R1 and R2 are fixed (megaproject agreements placed at the site their own description names, or SIF attraction agreements shown apart; the one-agreement note or a badge actually rendered, and the caveat made true)

VERDICT: tech_funding must not display until R1 and R2 are fixed (IBM's Bromont agreement and similar head-office placements corrected or marked per place; the one-agreement note rendered for the 52 CMA/CAs and 36 ERs where one agreement is over half)

VERDICT: innovation_chain may display

VERDICT: intl_patents must not display until R3 is fixed (label and lens text say "per year (annual mean)", EN and FR)

R4 does not block these layers, but the Ask corpus currently states a wrong figure (9% for 1.9%) and should be fixed and re-indexed before the next deployment of the Ask worker. To switch on `patents_ip` and `innovation_chain`, add `"audit": "qa/VERIFICATION_REPORT.md §18"` to each in `emit.py` and rebuild.

## 19. Re-audit round 3 of the F10-gated layers and International patents (2026-12-07)

Date: 2026-12-07. Scope: branch `fix-f10-layers` at f544923 ("Place megaprojects at their named site and fix the round-2 audit findings"), which commits the R1–R8 fixes and the rebuilt `data/processed/` and `web/public/data/`. Working tree clean apart from this audit. Same constraints as §17–§18: no network, `.env` and `web/.env.local` not read, no commit, no rebuild, writes only under `qa/audit/` (`f01`–`f07`) and this section. No builder under test is imported; every script reads `data/raw/` directly (grants.csv via `csv`, CIPO zips split on `|`, GAF and StatCan zips via `csv`) and runs with `python -I`. `fsa_weights.json` (reproduced in §17 d03) and `fsa_fallback.json` (re-derived here, f04) are read as data. No person names or street addresses are printed; recipient names are organisations.

The §18 outputs were never committed (`scores.json` last changed in e5b6a4e before f544923), so label changes are compared against `origin/main`.

### 19.1 Method

| Script | What it checks |
|---|---|
| `f01_named_sites` | Each `agreement_sites.json` entry: quote present in the agreement's own text (EN title/description too); named place looked up in the GAF as a CSD or population centre, with 2021 population, CMA/CA and ER. Then **every** tagged agreement of $50M+ starting in the window (26, $5,957.1M, 0 individuals), with its postal placement and English title + description, read one by one |
| `f02_site_followup` | French text and expected results of the 11 large agreements without a named site in English; Loyalist Township, St. Thomas and New Tecumseth in the GAF; the K0H split |
| `f03_federal_funding` | Full recompute of both lenses with the six agreements re-placed by **my own** GAF lookup (not `named_sites()`); every unit vs `federal_funding.json`; per capita and ranks postal-only vs named-site for the units the brief names; the Umicore residual; the >50% note on every unit using the rounded share |
| `f04_fallback_patents` | City votes re-derived from CIPO and grants.csv; own full-name CSD match, own multi-match filter by district residents, own lettering test; my placement vs `fsa_fallback.json` for **all 78** city-placed FSAs; the named R5/R6 cases; full CIPO recompute vs `patents.json`; per 100k, Canadian-owned share and ranks for 10 CMAs and 5 ERs |
| `f05_chain` | Adapted from e05: scale-up without NAICS 61/62/91; own percentiles, stage means and Track 1 rules vs `scores.json` for 41 CMAs and 76 ERs; labels vs origin/main; patents stage for 7 CMAs and 3 ERs |
| `f06_text_gate_residuals` | Inspector/`valueNote` rendering and which notes it can see; intl labels; caveats; guide status; m1/m7/m9/m10/m11 text; the R8 test's logic; Ask corpus now vs HEAD~1; R6 residual dollars and fractions; R9/m4 smallest bases |
| `f07_pytest.out.txt` | `pytest pipeline/verify -q`; `npx vitest run worker/corpus/methods.test.ts` |

### 19.2 What is confirmed correct

**Tests.** `pytest pipeline/verify -q`: **153 passed**. `vitest run worker/corpus/methods.test.ts`: 19 passed, including the new R4 test.

**R1 — Fixed (S1, S2 below).**
- **The six entries are right.** Every quote is in the agreement's own English description, and each place resolves to exactly one CMA/CA and ER in the GAF, the same as the builder:
  - NextStar ($500M, "battery manufacturing plant in Windsor, ON"): Windsor CSD → CMA 559 / ER 3570.
  - Air Products ($300M): Edmonton CSD → 835 / 4860.
  - IBM Phase 1.5 ($210M, "upgrades to Bromont, QC facilities"): Bromont CSD → Granby CA 450 / Montérégie 2435.
  - Cedar LNG ($200M, "export facility in Kitimat, BC"): Kitimat CSD → no CMA/CA / North Coast 5960.
  - Honda ($131.6M, "retool its Alliston, Ontario plant"): no CSD of that name; Alliston population centre → Toronto 535 / Kitchener–Waterloo–Barrie 3540 (New Tecumseth, 43,948 people, is in the Toronto CMA in 2021).
  - BHP ($100M, "potash mine in Jansen, Saskatchewan"): Jansen CSD (111 people) → no CMA/CA / Yorkton–Melville 4740.
- **Nothing wrongly on the list.** Of the other 20 agreements of $50M+, 19 name no site or name the recipient's own place (PowerCo in St. Thomas, which is in the London CMA; Entos in Edmonton; Delpharm in Boucherville; Resilience in Mississauga; Ford in Oakville; and so on). Dow (Calgary office), Ultium CAM (Montréal office) and P&WC name no site in English or French, so the rule correctly leaves them. One is missing in part (S1, Umicore).
- **Reproduction.** With my own placement, every one of 215 units matches `federal_funding.json` (max difference $0.01/yr); audit totals match: $10,326.9M tagged, $1,441.6M placed at a named site, $193.8M by postal fallback, $64.0M not placed.
- **Per capita, $ per person per year, postal-only → named site (mine) = bundle; rank of 41 CMAs or 76 ERs:**

| Unit | federal_reach | tech_funding |
|---|---|---|
| Windsor CMA | 6.97 (#30) → **262.73 (#3)** | 3.15 → 3.15 |
| Toronto CMA | 84.12 (#7) → **48.60 (#10)** | 39.34 (#3) → **31.96 (#4)** |
| Edmonton CMA | 23.59 (#18) → **67.91 (#7)** | 16.77 → 16.77 |
| Granby CA | 9.51 → **557.14** | 4.12 → **551.75** |
| Montréal CMA | 63.66 → 63.66 | 24.00 → 24.00 |
| ER 3570 Windsor–Sarnia | 5.05 (#42) → **172.61 (#5)** | 2.28 → 2.28 |
| ER 3530 Toronto | 80.11 (#9) → **41.91 (#18)** | 37.40 (#5) → **30.37 (#7)** |
| ER 2435 Montérégie | 60.15 (#11) → **91.19 (#8)** | 3.87 (#21) → **34.92 (#5)** |
| ER 4740 Yorkton–Melville | 0.64 (#73) → **286.21 (#2)** | 0.03 → 0.03 |

Also ER 5960 North Coast: reach 1.29 → **813.55 (#1)**; ER 3540: 38.70 → 58.47.

**R2 — Fixed.**
- `Inspector.tsx:24` now renders `valueNote()` beside every value that is not blocked or N/A, and `valueNote` (`i18n.ts:155-162`) gives the EN and FR text for both notes.
- `valueNote` matches only at the start of the note. That is where the builder puts both notes (`metrics.py:297-304`): 66 federal-reach and 88 tech notes begin "one agreement is N%", 13 + 77 (plus sub-areas) begin "0: no disclosed agreement". No note has the phrase anywhere else.
- **The test uses the rounded share** (`metrics.py:294-295`). Recomputed on every unit with my totals: 0 disagreements. Six units whose exact share is 50.02–50.41% (CMA/CA 481, 543, 546, 610, 920, 995) round to 50 and correctly carry no note.
- The caveat's claim "the value notes when one agreement is over half the total" is now true (but see S2 for its first clause).

**R3 — Fixed.** `pct_patents_per_100k` and `epo_patents_per_100k` read "… per 100k per year (annual mean)" / "… pour 100 000 hab. par an (moyenne annuelle)" (`i18n.ts:179-180`). The lens text says "per year (annual mean)" in EN and FR (`Shell.tsx:107`), and the `intl_patents` caveat says "per 100k per year (annual mean of priority years 2019-2023…)".

**R4 — Fixed.** `chunk.ts:5` splits on `(?<=[.!?])\s+` and keeps every character; the new test checks that the joined words equal the input. The rebuilt corpus contains "1.9% of applications" and no longer "Canadian party. 9% of applications".
- The corpus shrank from 10,273 to 7,300 entries. All 2,970 card entries removed are for the five hidden layers (456 each for patents, retention, PCT, EPO, reach and tech; 234 chain), plus their 5 caveat entries.
- So Ask no longer cites layers that do not display. When any of them is switched on, the corpus must be rebuilt and re-indexed.

**R5 — Fixed.** No placed fallback FSA uses D/F/I/O/Q/U or a W/Z first letter; 120 such codes are now unplaced for that reason. CSD names are matched whole: P2C ("sudbury") and B7E ("richmond") are now unplaced. Multi-matches are filtered by the district's residents.

**R6 — Partly fixed (S4).** H4Y (Dorval / Montréal) is now placed in Montréal (0.82 agreement on one CMA/ER). K2X, L3J and N8V stay unplaced (see S4).

**Fallback re-sampled in full.** My placement agrees with `fsa_fallback.json` on **all 78** city-placed FSAs, 0 differences; all 78 CSDs and CMA/ER codes are listed against the GAF in `f04` (e.g. M5K n=4,699 → Toronto; V7X → Vancouver; R0X "rosser" → Winnipeg 4660; Y1H → Whitehorse). There are 80 entries in all (2 by area) and 443 unplaced.

**Patents (after R5/R6).**
- Located share is 93.60% (19,835.0 of 21,190.5 fractions; 539.0 by fallback), against 93.62% in §18. The caveat's "93.6%" holds.
- Every unit matches `patents.json` (max difference 0.0005 in total, 0.00005 in share).
- Per 100k per year, mine = bundle:
  - **Toronto 12.85, rank 8 of 41; Montréal 14.02, rank 5.**
  - Ottawa–Gatineau 12.83 (#9); Vancouver 12.90 (#7); Calgary 22.75 (#1); KCW 20.72 (#2); Guelph 12.69 (#10).
  - ERs: Toronto 12.47; Montréal 17.36; Calgary 21.89.
- Canadian-owned share matches to 0.1 (rounding).

**innovation_chain — §18 clearance holds.** 0 mismatches against `scores.json` for 41 CMAs and 76 ERs. Exactly the same **7 Track 1 labels** changed against origin/main as in §18, and no other: Regina, Thunder Bay and Winnipeg became "Low across stages"; Victoria and Ottawa–Gatineau became "Startups ahead of scaleups"; Trois-Rivières and Windsor became "Growth ahead of research".
- Patents-stage spot checks, now vs origin/main: Toronto 81.71 vs 69.51 (the M5K fallback); Montréal 89.02 vs 89.02; Windsor 25.61 vs 25.61; Edmonton 71.95 vs 74.39; Ottawa–Gatineau 79.27 vs 81.71; KCW 96.34 vs 96.34; Vancouver 84.15 vs 84.15.
- ERs: Toronto 88.82 vs 86.18; Montréal 96.71; Windsor–Sarnia 51.97. No Toronto, Edmonton or Ottawa label depends on these shifts.
- No leakage warning is raised; `ip_leakage_assessable: false` ships.

**patents_ip — §18 clearance holds.** The values move only by the R5/R6 fallback changes, covered above.

**R7 — Fixed.** REACH.status is "Not shown yet ({reason})" / "Pas encore affiché ({reason})".

**R8 — Fixed (S6).** `test_audit_keys_name_a_real_verdict` (`test_stage_inputs.py:146-159`) finds the referenced section and requires the line `VERDICT: <layer> may display` in it. In memory, it passes `patents_ip` with §18 and fails `federal_reach` with §17 or §18.

### 19.3 Findings

**S1 — MINOR (federal_reach): Umicore's $551.3M plant in Loyalist Township is spread by the K0H postal split, so 26% of it leaves the Kingston CMA.** (`pipeline/builders/agreement_sites.json`; `federal_funding.py:133-137`; `f01`, `f02`, `f03`)
- **What the agreement says.** The description names "Loyalist Tonwship, Ontario" (sic) and the French text "dans le canton de Loyalist". In the GAF, Loyalist is wholly in Kingston CMA 521 and ER 3515.
- **Why the list skips it.** The recipient's postal code (Bath, K0H) is in the same township, so the reviewer kept the postal placement. But K0H places 74.0% in Kingston, sends 26.0% ($143.3M) to no CMA/CA, and puts 3.6% ($19.6M) in ER 3510 Ottawa.
- **Effect.**
  - Kingston CMA reach would rise from 541.47 to 726.65 (still #1).
  - ER 3515 would rise from 256.39 to 265.56; ER 3510 would fall from 47.05 to 44.03.
  - No rank changes.
- **Fix:** add `{"owner_org": "ic", "ref_number": "033-2023-2024-Q2-514586", "quote": "dans le canton de Loyalist", "place": "Loyalist", "province": "35"}`. Restate the rule as "the named site's CMA/ER differs from where the postal code places it", which covers split FSAs.

**S2 — MAJOR (federal_reach, tech_funding): the displayed caveat says every agreement is placed at the recipient's postal code, which is no longer true for $1,441.6M.** (`pipeline/builders/emit.py:35-38`; `f06`)
- `PLACED_AT_OFFICE` still begins "each agreement is placed at the recipient's postal code, often a head office…".
- Six agreements ($1,441.6M, 14% of placed dollars) are now placed at the site their description names. Each decides the leader in its place (Windsor 97.3%, Granby 98.3%, North Coast 99.8%, Yorkton–Melville 99.8%).
- A reader who checks Windsor's 262.73 against the recipient's Toronto address would conclude the map is wrong.
- **Fix:** "each agreement is placed at the recipient's postal code (often a head office or a national pass-through organisation), except agreements of $50M or more whose own description names the site in another place, which are placed there (pipeline/builders/agreement_sites.json, with the quoted phrase)". Then rebuild, which also refreshes the Ask caveat entries.

**S3 — MINOR (federal_reach, tech_funding): single agreements set the top of every reach ranking, and the map does not mark them.** (`web/src/lens.ts:159-162`; `Inspector.tsx:24`; `f03`)
- The top 5 of the 41 CMAs on reach are Kingston, London, Windsor, Guelph and Hamilton. The largest agreement is 96–98% of each total (Hamilton 79.6%).
- The top 5 ERs are North Coast (an LNG export terminal), Yorkton–Melville (a potash mine), Kingston–Pembroke, London and Windsor–Sarnia, each at 97–99.8%.
- Among CAs: Sorel-Tracy reach 1,278.51 (99.8%), Granby 557.14, Sault Ste. Marie 552.87; on tech, Granby 551.75 (99.3%).
- The values and placements are correct, and the note now shows in the inspector (R2). But the colour class says nothing about it.
- **Fix (recommended, not blocking):** a hatch or outline on the map for units where one agreement is over half, or a toggle to show SIF Stream 3 "Attraction" apart, as R1 offered.

**S4 — MINOR (fallback, R6 residual): a community that is not a CSD still splits the vote.** (`fsa_fallback.py:150`, which calls `csd_places()` without population centres; `f04`, `f06`)
- K2X: 31 votes for Ottawa and 26 for Stittsville.
- L3J: 61 for Lincoln and 57 for Beamsville.
- Stittsville and Beamsville are population centres, not CSDs, so their votes resolve to nothing. N8V fails only because 35 of 44 (0.795) say Windsor.
- **Effect: none on any figure.** All three hold 0.0 patent fractions in 2017–2021 and about $0.11M of tagged agreements.
- **Fix:** resolve votes with `csd_places(centres=True)`, as `named_sites()` already does.

**S5 — MINOR (intl_patents, patents_ip): R9 and m4 are still open; no minimum base is applied.** (`metrics.py:247, 322-334`; `f06`)
- **Still shown and ranked:**
  - Sept-Îles 0.01 PCT applications per 100k per year from 0.013 fractions in five years; Matane 0.04; Baie-Comeau 0.06.
  - The ER "North" shows **0.0** (status ok) from 0.002 fractions, which reads as a true zero.
  - CIPO: Campbellton 0.09 from 0.07 applications; Nunavut 0.21; Nord-du-Québec 0.18.
- **Why it does not block.** The values are computed correctly, the intl caveat explains the census-division spreading, and no diagnosis uses the intl layer.
- **Fix:** N/A or a "fewer than 1 application" flag below a minimum total, for both layers.

**S6 — MINOR (gate, R8): the verdict test matches a substring and reads only the cited section.** (`pipeline/verify/test_stage_inputs.py:159`)
- `"VERDICT: x may display" in body` would also accept a line such as "VERDICT: x may display only after …".
- A later section that withdraws a verdict would not be seen.
- **Fix:** match the whole line (`^VERDICT: {lid} may display$`, multiline), and fail if any later section has a `VERDICT: {lid} must not display` line.

**Minor items from §17 (unchanged code unless stated):**
- **Still open:**
  - m1: `SPEC.md:176` still says "area-weighted overlap" beside the population rule.
  - m2.
  - m3: the 45,718 people outside every FSA polygon and the 189 in unweighted official FSAs are still not on How to read.
  - m4 (S5).
  - m5: the duplicate inventor names. `PT_Data_Dictionary.zip` is in the manifest, but its extracted xlsx is not.
  - m6, m8.
  - m9: `score_pipeline.py` still calls `track2(scores, reach)`.
  - m10: caveats still render `lang="en"` in French mode, `Shell.tsx:286`.
  - m11: CAs are not in `scores.json` and `lens.ts:135` colours them as "Not computable".
  - m12.
- **Partly fixed:** m7. "Agreements over $25k" is stated, but the label "Federal innovation funding per person ($/yr)" still omits "committed".

### 19.4 Verdict

| Item | Status |
|---|---|
| R1 | Fixed (S1 residual; S2 caveat) |
| R2 | Fixed |
| R3 | Fixed |
| R4 | Fixed (corpus must be rebuilt and re-indexed when layers switch on) |
| R5 | Fixed |
| R6 | Partly fixed (S4; no effect on any figure) |
| R7 | Fixed |
| R8 | Fixed (S6) |
| R9 | Not fixed (S5; does not block) |

| Severity | Count | Items |
|---|---|---|
| CRITICAL | 0 | |
| MAJOR | 1 | S2 (funding caveat contradicts named-site placement) |
| MINOR | 5 | S1, S3, S4, S5, S6 (plus open §17 minors m1–m6, m8–m12 and partly m7) |

VERDICT: patents_ip may display

VERDICT: federal_reach must not display until S2 is fixed (the caveat states that reviewed agreements of $50M or more are placed at the site their own description names, not at the recipient's postal code)

VERDICT: tech_funding must not display until S2 is fixed (same caveat; IBM's Bromont agreement now sets Granby at 551.75 and lowers Toronto)

VERDICT: innovation_chain may display

VERDICT: intl_patents may display

To switch on `patents_ip`, `innovation_chain` and `intl_patents`, add `"audit": "qa/VERIFICATION_REPORT.md §19"` to each in `emit.py`, then rebuild and re-index the Ask corpus. The R8 test passes for these three against this section. It will fail for `federal_reach` and `tech_funding` until a later section clears them after S2. S1 is a one-line addition to `agreement_sites.json` and should go in the same change.

## 20. Scoped check of S1, S2 and S6 (2026-12-07)

Date: 2026-12-07. Scope: the uncommitted fixes on `fix-f10-layers` over f544923 (`git diff HEAD`: `agreement_sites.json`, `emit.py`, `test_stage_inputs.py`), with `data/processed/` and `web/public/data/` rebuilt from them. Same rules as §17–§19: no network, no builder import, no commit or rebuild, writes only `qa/audit/f08_*` and this section. `f08_scoped_s1_s2_s6.py` reads grants.csv and the GAF directly and places the named sites with its own GAF lookup. It compares the rebuilt outputs with the committed ones, exported with `git show HEAD:` (`federal_funding.json`, `regions.json`, `scores.json`).

**(a) S2 — Fixed. The federal_reach and tech_funding caveats are now true.**
- **What the caveat says.** Both `layers.json` caveats read "each agreement is placed at the recipient's postal code … except 7 reviewed agreements of $50M or more whose own description names their site (Windsor, Edmonton, Bromont, Kitimat, Alliston, Jansen, Loyalist), which are placed there".
- **Checked against `agreement_sites.json`:**
  - There are 7 entries, each worth $100M–$551.3M.
  - Each quote is in the agreement's own text.
  - Each place resolves in my GAF lookup to one CMA/ER, and that CMA/ER differs from the postal placement.
- **The list cannot drift.** `emit.py` reads the count and the places from the same file the builder uses.
- **Every agreement falls in one of the two stated cases.** My recompute reproduces every unit using either the postal placement or one of these 7 named sites: max difference $0.01/yr.

**(b) S1 — Fixed.**
- **Placement.** Umicore ($551.3M, quote "in Loyalist Tonwship, Ontario", the source's spelling) now sits wholly in Kingston CMA 521 and ER 3515. `dollars_placed_at_named_site` is $1,992.9M ($1,441.6M plus $551.3M).
- **Federal reach, $ per person per year, mine = bundle now (committed bundle in brackets):**
  - Kingston 726.65 (541.47), rank 1 of 41.
  - ER 3515 Kingston–Pembroke 265.56 (256.39), rank 3 of 76.
  - ER 3510 Ottawa 44.03 (47.05), rank 16.
  - These are exactly the §19 predictions.
- **Largest-agreement share, mine = bundle:** Kingston 98.0%, ER 3515 97.1%, ER 3510 17.2%. The "one agreement is N%" note is present where it is over 50% and absent for ER 3510.

**(c) Nothing else moved.**
- Against the committed `federal_funding.json`, only CMA 521 and ERs 3510 and 3515 change, and only in the reach total, SIF, agreement count and top-agreement keys.
- In `regions.json`, 7 metric records change, all federal-reach records of those three units.
- Technology funding is unchanged everywhere: Umicore is not tagged AI, quantum or semiconductors.
- Placed and unplaced totals are unchanged ($10,262.9M placed, $64.0M not placed).

**(d) The three layers switched on show what §19 cleared.**
- **Display state.** `patents_ip`, `innovation_chain` and `intl_patents` have `display: true` with `"audit": "qa/VERIFICATION_REPORT.md §19"`. No reason is set, and the "independent re-audit pending" caveat is gone.
- **Values unchanged.**
  - `scores.json` is identical to the committed one.
  - No patents, ownership, PCT, EPO or scale-up metric changed in `regions.json`.
  - Values as cleared: Toronto 12.85 patent applications per 100k per year, 92.3% Canadian-owned, PCT 10.39, EPO 6.98; Montréal 14.02 / 93.0 / 13.67 / 13.0; chain labels as in §19.
- **Still held back.** `federal_reach` and `tech_funding` remain `display: false`, with no audit key.

**(e) S6 — Fixed for whole lines (S6 remainder still open, MINOR).**
- **Pytest.** `pytest pipeline/verify -q`: **153 passed** (`f08_pytest.out.txt`).
- **What the test accepts.** It now compares whole stripped lines, backticks removed. It accepts "VERDICT: patents_ip may display". It rejects "… may display only after X", a longer layer id, and "must not display until …".
- **§19 against the test.** The test clears exactly the three layers §19 cleared.
- **Still open (MINOR).** A later section that withdraws a verdict is still not consulted. Suggested fix: fail if any section after the cited one has a `VERDICT: <layer> must not display` line.

**Findings.** None new. Still open from §19: S3, S4, S5, the S6 remainder above, and the §17 minors listed in §19.3. None blocks.

VERDICT: patents_ip may display

VERDICT: federal_reach may display

VERDICT: tech_funding may display

VERDICT: innovation_chain may display

VERDICT: intl_patents may display

To switch on `federal_reach` and `tech_funding`, add `"audit": "qa/VERIFICATION_REPORT.md §20"` to each in `emit.py`, rebuild, and re-index the Ask corpus. The S6 test passes them against this section. The three layers already on may keep §19 or move to §20; both sections clear them.
