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
