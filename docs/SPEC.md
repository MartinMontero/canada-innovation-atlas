# Atlas of Canadian Innovation — Specification

Status: **Phase 0 baseline.** Derived from the "Canadian Innovation Hex Map Framework" document. Figures cited there are not yet verified; see §9.

## 1. Purpose

A static, open-data web atlas that combines:

- the **diagnostic method** of atlasofinnovation.eu (0–100 percentile pipeline, break and disconnect rules), and
- the **equal-area 4X hex-map interface** of karpathy.ai/usaciv and canadahex.ca,

so a reader can move from national bottleneck diagnostics down to metropolitan tile yields.

## 2. Custom specification

`CUSTOM_SPEC.md` was created on 2026-11-29 from the owner's Google Doc (read through the Google Drive connector). Its requirements C1–C10 are merged below. Where they conflict with the rest of this file, §2.1 wins.

### 2.1 Overrides (2026-11-29, from CUSTOM_SPEC.md)

1. **Three maps, not one (C1).** The app has an **Innovation** map (Tracks 1 and 2), an **Economy** map (4X yields), and a beta **Atlas of AI** map. Each is a top-level view; lenses belong to a map.
2. **New Innovation layers (C2, C4).**
   - *Top researchers:* Canada Research Chairs, Canada Excellence Research Chairs, and CIFAR AI Chairs per capita, by host institution → CMA/ER. This becomes a fifth Science indicator.
   - *Technology-area funding:* federal grants and contributions tagged AI, quantum, semiconductors, and other strategy areas, per capita. Shown as its own lens; not part of the Track 1 score.
3. **Atlas of AI (C6), beta.** Layers: AI compute and data-centre sites, AI talent, and business AI adoption. Sources are identified during Phase 1 and logged in `data/ISSUES.md` if not available. The map ships only with layers whose sources pass Phase 2.
4. **Findings (C7).** Every "Key Findings" card is generated from verified data by a builder. No hand-written numbers.
5. **Estimated startup counts (C8).** If regional startup counts are estimated, the method is explained on "How to read" and values carry `is_estimated: true`.
6. **Disclaimer (C9).** "Personal project, not an official Government of Canada, Statistics Canada, or ISED product."
7. **Feedback (C10).** A "Send a suggestion" link on "How to read". The owner picks the target (mailto or form URL) before Phase 4.

## 3. Geography

Four nested Statistics Canada 2021 Standard Geographical Classification (SGC) levels. Each must be synchronized explicitly.

| Level | Units | Role |
|---|---|---|
| Provinces & Territories | 10 + 3 = 13 | Macro R&D and VC aggregates; OECD TL2 |
| Economic Regions (ER) | 76 | National choropleth coverage; NUTS 2 analogue |
| Census Divisions (CD) | 293 | Native key for OECD REGPAT; canadahex base |
| CMAs / CAs | 41 CMAs + 111 CAs = 152 | Primary innovation-chain units (CMAs); emerging hubs (CAs) |

Scoring runs on the **41 CMAs** and **76 ERs**.

## 4. Grids and projection

- **CRS:** Canada Albers Equal Area Conic, ESRI:102001 (or EPSG:11899). Conformal projections (EPSG:3347, EPSG:3978, Web Mercator) are not allowed for tessellation.
- **Equal-area check:** hex area variance < 0.5%.
- **National base grid:** 20 km flat-to-flat, ~26,251 land hexes, 346.4 km² each.
- **Corridor insets:** 10 km flat-to-flat, on demand, for Quebec City–Windsor, Lower Mainland–Vancouver Island, and Calgary–Edmonton.
- **Terrain:** NRCan 2020 Land Cover via Cloud-Optimized GeoTIFF range requests, reading only the low-resolution overview (target < 5 MB, not the 2.1 GB raster). Biomes: Tundra, Boreal Forest, Temperate Forest, Prairies/Cropland, Alpine/Barren, Wetland, Water.

### 4.1 Phase 3 build (2026-11-30)

- **CRS:** ESRI:102001. EPSG:11899 is not in this PROJ database.
- **Hexes:** pointy-top, flat-to-flat 20 km (346.41 km²). Measured geodesic deviation is at most 0.002%; the spec allows 0.5%.
- **National grid:** 28,388 hexes.
  - Hex centres are placed inside the 2021 cartographic province polygons, which include inland water.
  - 1,843 hexes are majority-water (lakes).
  - The 26,545 non-water hexes come to 4.6% more than StatCan's 8,788,703 km² land area at this resolution.
  - The framework's ~26,251 relied on an unverified 9,093,507 km² land figure.
- **Region labels:** taken at the hex centre from the repaired layers, with two fixes:
  - 29 ER and 37 CD labels fell in gaps between polygons and were filled from the nearest polygon (≤ 10 km).
  - 6 ER and 13 CD labels at provincial borders (60°N) were re-assigned so they nest in the hex's province.
- **Small CMA/CAs:** every one of the 152 gets a city hex, so those smaller than a hex still appear.
- **Corridor insets (10 km):**

  | Inset | Hexes | Members |
  |---|---|---|
  | Windsor–Québec | 1,941 | 19 CMAs |
  | BC coast | 251 | 7 CMA/CAs |
  | Calgary–Edmonton | 641 | 3 CMA/CAs |

  Each inset is the convex hull of its members, buffered by 15 km and clipped to land.
- **Terrain:** the majority of 19 sample points per hex on the NRCan 2020 overview. Biome mapping follows the official Class Index (`data/raw/nrcan/ClassIndex_v2.pdf`):

  | Classes | Biome |
  |---|---|
  | 1, 2, 8 | Boreal forest |
  | 5, 6 | Temperate forest |
  | 10, 15 | Prairie / cropland |
  | 11–13 | Tundra |
  | 14 | Wetland |
  | 16, 19 | Alpine / barren |
  | 17 | Urban |
  | 18 | Water |

- **GDP boundary vintage:** 35 of 41 CMAs in 36-10-0468-01 carry 2011- or 2016-vintage DGUIDs (34 CMAs with 2011 DGUIDs, plus Ottawa–Gatineau, whose two parts are 2016), while population uses 2021 boundaries.
  - Each CMA carries `gdp_boundary_flag`, set where its 2022 population differs by more than 2% between 2016 and 2021 boundaries. 13 CMAs are flagged, including Ottawa–Gatineau, Halifax, Kingston and Saskatoon.
  - Ottawa–Gatineau GDP is published only as two provincial parts; the builder sums them.
- **CA GDP:** 111 values, all imputed per §5.6 and shown with ≈. In PEI and the territories, which have no CMA, the provincial total is the non-CMA residual.
- **Business density:** uses June 2026 counts with 2025 population, the latest available. This is a stated exception to F12.

### 4.2 Phase 4 web app (2026-11-30)

- **Stack:** Vite 8.3.8, React 19.1.10 and TypeScript 7.0.2 (strict, `noUncheckedIndexedAccess`). Versions are pinned exactly and were published at least two weeks before the build. There is no backend and no runtime key.
- **Map:** a Canvas 2D hex renderer.
  - Fills are one `Path2D` per colour, rebuilt only when the lens changes; pan and zoom change only the transform.
  - It draws province and CMA borders, city markers, CMA labels by zoom level, and University Wonders.
  - Corridor presets load the 10 km insets on demand; the Atlantic and North presets fit the national grid.
- **Lenses:** Terrain, Economy (GDP per person), Business density and Venture capital (province).
  - Science, Innovation chain, Federal reach and Patents are listed but disabled, with their `layers.json` reason.
  - Quantile classes use only `ok` values. CAs are grey "estimated, not ranked". Provinces with no VC deals get their own colour.
- **Panels:**
  - an Inspector with every metric's status, vintage badge, ≈ estimates and blocked reasons, stage percentiles and diagnosis;
  - a sortable Rankings table (CMAs and provinces, † for boundary-flagged GDP);
  - a Region Explorer scatter (41 CMAs, size by population, hollow points for flagged GDP);
  - Key Findings (§2.1 C7) and a "How to read" dialog.
- **No hand-written statistics:**
  - Findings are generated by `pipeline/builders/findings.py` from the metrics, and emission fails if a finding uses a hidden layer.
  - Every count in the prose (hex area, peer-group sizes, boundary-vintage counts, VC period) is computed from the bundle in `web/src/stats.ts`. Doing this corrected a hand-typed "34" to 35.
- **EN/FR:** every UI string, lens, legend, metric, stage, outcome and caveat is bilingual. Numbers use `Intl` with `en-CA` / `fr-CA`. Province names come from the official bilingual boundary names. The language choice is stored per viewer.
- **Feedback (C10):** `web/src/config.ts` `FEEDBACK_URL` is `null` until the owner chooses a target; the dialog then says the channel is not set.
- **Checked in a browser (built preview):** no console errors; the inset loads; Toronto's inspector values match the Phase 2 independent recomputation; French throughout; no horizontal scroll at 375 px.

## 5. Metrics and scoring

### 5.1 Indicators

| Stage | Indicators (per capita unless noted) |
|---|---|
| Science | Tri-Council grants (NSERC, CIHR, SSHRC); OpenAlex papers 2021–2025; share of top-10% cited papers; public R&D personnel (or university STEM share where suppressed) |
| Patents & IP Retention | Canadian-inventor patents (OECD REGPAT, USPTO PatentsView); **Domestic IP Retention Rate** = share of Canadian-inventor patents assigned to Canadian entities |
| Startups | Business openings in knowledge-intensive sectors (professional/scientific/technical services; information & cultural/ICT; high-tech manufacturing); BIGS SME beneficiary density |
| Scaleups & Capital | High-growth enterprise density; CVCA VC dollars and deals (multi-year rolling where available) |
| Economy / 4X | GDP (Gold); BERD and industry specialization |
| Deep-Tech Reach | Global Innovation Cluster footprint; NRC-IRAP contributions; SIF awards; BDC Capital / Canada Growth Fund equity |
| Policy exposure | Bill C-15 enhanced SR&ED; SME tech density |

### 5.2 Normalization

- Each indicator → **0–100 percentile rank** across the peer set (41 CMAs or 76 ERs). Median = 50.
- Suppressed or missing indicators are **excluded** from the stage average. They are never zero-filled.

### 5.3 Track 1 — General Innovation Chain

Stages: Science → Patents & IP → Startups → Scaleups.

- **Stage score** = mean of its indicator percentiles.
- **Strong:** stage score > 60.
- **Pipeline break:** a stage drops by **≥ 20** points from a prior stage whose score is **> 50**.
- **IP Leakage Warning:** Patent intensity > 60 and Domestic IP Retention < 40.
- **Outcome labels:** *Chain works*; *Science ahead of startups*; *Patents leaking abroad*; *Startups ahead of scaleups*; *Growth ahead of research*; *Low across stages / No clear break*.

### 5.4 Track 2 — Deep-Tech & Federal Reach

- **Base Score** = mean(Science, Patents, Startups).
- **Reach Score** = percentile rank of GIC + IRAP + SIF + BDC/CGF intensity per capita.
- **Disconnect:** ≥ 25-point gap between Base and Reach.
- **Categories:** *Strong base, strong reach*; *Base ahead of reach*; *Reach ahead of base* (requires ≥ 3 active projects); *Small base*; *In line*.

### 5.5 4X yields

- **Gold:** CMA GDP at basic prices (imputed CA GDP shown with ≈).
- **Science:** Tri-Council grants and OpenAlex citation density.
- **Industry:** BERD and high-tech employment.
- **Growth:** scaleups and VC intensity.
- **Wonders (purple badges):** top 25 Canadian research universities by OpenAlex 2021–2025 citations, plus verified regional anchors (e.g., Prairie Quantum Corridor).
- **Cluster Beacons (diamonds):** the five GIC hubs and major SIF / CGF deals.

### 5.6 Imputation

- 111 CAs lack official CMA GDP. Apportion residual non-CMA provincial GDP by worker or population share.
- Tag `is_estimated: true`. Render with ≈.

### 5.7 Phase 2 method rulings (binding on Phase 3 builders)

From the adversarial audit in `qa/VERIFICATION_REPORT.md`. Finding numbers refer to that report.

| # | Ruling |
|---|---|
| F1, F2 | CMA science counts come **only** from `openalex/cma_distinct_works_2021_2025.json` (distinct works with a directly affiliated author in the CMA, umbrella records excluded). Never sum per-institution counts across institutions. Per-institution counts are for Wonders and inspector cards only. |
| F3 | Federal-department and HQ geocoding bias stays visible: excluded umbrella records and their works are listed on "How to read". Ottawa–Gatineau's science score carries an "HQ attribution" caveat badge. |
| F5 | Grants are attributed to CMAs through an **institution → CMA crosswalk** (council recipient institution → OpenAlex/ROR institution → CMA polygon), stored in `data/processed/` with every match method recorded and an audited match rate per council. Unmatched dollars are reported, not dropped silently. Proactive Disclosure postal codes are a secondary check, not the primary source. |
| F6 | Grant dollars: use council **annual payment** files (NSERC/SSHRC "amount" per fiscal year; CIHR amount paid in that fiscal year), never multi-year commitment totals. Proactive Disclosure is deduplicated to the latest amendment per agreement before any use. Commitments and payments are never mixed. |
| F7 | Tri-agency programs inside the SSHRC file (Research Support Fund, CFREF, Canada Research Chairs, NFRF, CBRF) are separated from SSHRC research grants. CRC records become the CUSTOM_SPEC C2 research-chairs layer. Fiscal-year coverage differs by council (SSHRC lacks 2025-26); per-capita grant metrics use the common window 2021-22 to 2024-25. Self-booked council admin rows are excluded. |
| F9 | Point-in-polygon work uses the repaired layer in `data/processed/boundaries/`. |
| F10 | FSA → CMA assignment uses area-weighted overlap of the FSA polygon with CMA/CA polygons, not a single representative point. FSAs outside every CMA/CA go to the provincial non-CMA residual. |
| F11 | Business counts (33-10-1176-01) are **locations**, CMA level only; CAs show N/A. Joins use DGUID, never names. 33-10-0722-01 openings are used at provincial level only (91.5% suppressed below that). |
| F12 | Every per-capita ratio uses population for the **same reference year** as its numerator (e.g., GDP 2022 ÷ population 2022). |
| F4, F8 | Fixed in Phase 2: every manifest entry is hashed and the hash is verified by a test (so any post-fetch edit fails); tests parse raw HTML; all 13 CVCA provincial rows are pinned; every CMA/CA with institutions must have a distinct-works row; repaired boundaries are checked against raw (unchanged if valid, area within 1% and full-ring envelope within 0.01° if repaired); missing raw data fails from Phase 2; GDP tolerance 0.01%. Round-2 corruptions (Saguenay re-inflated, offsetting CVCA edit) now fail. |

### 5.8 Phase 3 entry conditions (open MAJOR findings from the Phase 2 re-audit)

The Phase 2 gate passed with 0 CRITICAL. These must be closed before the named layer is **displayed**; Phase 3 builders may start, but must render the layer as unavailable until its condition is met.

| # | Blocks | Condition |
|---|---|---|
| N1 | CMA Science score | **Closed (re-audit §13–§15, 2026-11-30); science layer displays.** Rule (`openalex_cma.government_excluded`): a government-typed institution is jurisdiction-wide when it is a jurisdiction root or is geocoded inside a capital's CMA/CA. 320 records (68,336 works) are reported as government science totals. The Canadian Space Agency (Longueuil) keeps its location; the Nova Scotia Health Authority, typed government and based in Halifax, is treated as province-wide. Original finding: federal and provincial government science bodies are treated **uniformly**. The children-based umbrella rule drops AAFC/NRC/ECCC/DFO (32,411 works) but keeps NRCan, DND, PHAC, StatCan and Health Canada in Ottawa, and drops the Canadian Space Agency whose HQ is in Longueuil. Required: one explicit list of government records with a stated attribution (lab location where OpenAlex has the lab as its own institution; otherwise a separate national "federal science" row), applied to every department, with a test. |
| N2 | ER Science score | **Closed (re-audit §13–§15, 2026-11-30):** `data/raw/openalex/er_distinct_works_2021_2025.json` covers 74 of 76 ERs, plus population from 17-10-0150-01. Original condition: a distinct-works source for the 76 Economic Regions, built the same way as the CMA file (institutions → ER polygon → OR-query), since summing institutions is forbidden (F1/F2). |
| F10 | Grant layer (FSA route) | FSA → CMA weighting by **population**, not area. Area weighting sends Yellowknife's X1A (273,151 km², 0.05% inside the CA) to the territory residual. Requires 2021 dissemination-area populations and boundaries as a new Phase 1 source. |
| F5 | Grant layer | The institution → CMA crosswalk must reach ≥ 98% of dollars per council before display; unmatched dollars are reported. |
| N3 | CMA/CA Science display | A CA with no geocoded OpenAlex institution shows "no research institutions located here", not 0 and not a percentile. |
| N4 | Labels | Names come from the 17-10-0148-01 population table by DGUID, not from boundary-part names (CMAUID 505 is labelled with its Quebec part). |
| N6 | Science per capita | 5-year flows (2021–2025) divide by the mean population of 2021–2025. The top-100 OR-query cap biases the 10 largest CMAs low by up to ~3%; disclose it on "How to read". |

## 6. Data sources

Statistics Canada WDS REST: `https://www150.statcan.gc.ca/t1/wds/rest/getFullTableDownloadCSV/{PID}/en` → static ZIP CSV at `https://www150.statcan.gc.ca/n1/tbl/csv/{PID}-eng.zip`. Use an explicit custom User-Agent.

| Domain | Source | Tables / endpoints | Grain | Caveats |
|---|---|---|---|---|
| Boundaries & land cover | StatCan ArcGIS + NRCan 2020 Land Cover COG | 2021 SGC boundaries; NRCan overview | PR/T, ER, CD, CMA/CA | Request per province if payload times out |
| Population & labour | StatCan WDS | 17-10-0005-01; 17-10-0135-01; 98-10 (2021 Census Profiles) | PR/T, ER, CD, CMA/CA | Census = 2021; enforce exact "Total -" matching |
| GDP (Gold) | StatCan WDS | 36-10-0468-01 (CMA); 36-10-0222-01 (Prov/Terr) | 41 CMAs + residual | ~3.5-yr lag (2022 data); impute CAs |
| R&D | StatCan WDS | 27-10-0273-01; 27-10-0359-01; 27-10-0360-01; 27-10-0363-01; 27-10-0024-01; 27-10-0334-01 | Canada, PR/T, select CMAs | Pre-2012 HERD not comparable |
| Science output | OpenAlex API; open.canada.ca Proactive Disclosure; CIHR dataset `49edb1d7-5cb4-4fa7-897c-515d1aad5da3` | Works & citations 2021–2025; NSERC/CIHR grants | Institution / postal code → CMA & ER | Cap single-institution annual spikes at 3× historical mean; HQ grant-booking bias |
| Patents & IP | OECD REGPAT; USPTO PatentsView | Canadian-inventor patents, geocoded | TL3 / CD / inventor city | OECD tables may revert to TL2 for Canada |
| Business dynamics | StatCan WDS | 33-10-0304-01; 33-10-0164-01; 33-10-0722-01; 33-10-0219-01; 33-10-0221-01 | PR/T, CMA | HGF definitions differ (see §7) |
| Clusters & VC | ISED GIC registry; open.canada.ca NRC-IRAP / SIF; CVCA reports | GIC project registry; CVCA period reports | Project postal code / city | Tag reporting period; flag 0-deal jurisdictions |

## 7. Methodological caveats (must appear in the "How to Read" modal)

- **High-growth definitions differ.** Eurostat: 10+ employees, > 10%/yr over 3 years. StatCan BIGS: ≥ 10 employees, ≥ 4 years old, > 72.8% cumulative 3-yr growth (> 20%/yr). Never mix in one benchmark table without a footnote.
- **HQ attribution bias.** National bodies (e.g., NRC) book awards centrally.
- **Residence vs. workplace.** Census employment is by place of residence, not workplace.
- **Mega-round distortion.** Use multi-year smoothed VC where available.
- **Indigenous boundaries.** If Canada Lands Survey System boundaries are shown, carry the survey disclaimer.

## 8. Build phases

| Phase | Mode | Output | Gate |
|---|---|---|---|
| 0 Contract & golden benchmarks | Single turn | CLAUDE.md, this file, hooks, `pipeline/verify/golden_benchmarks.json`, parser tests | `pytest pipeline/verify` green |
| 1 Open-data ingestion | 4 parallel workers (A–D) | `data/raw/`, `data/manifest.json` | Syntax/schema hooks green; no 403/404 unlogged |
| 2 Adversarial QA | Fresh-context adjudicator | `qa/VERIFICATION_REPORT.md` | 0 critical failures; golden reconciliation; 16 canary cities; 10 CMAs hand-audited |
| 3 Hex & pipeline compiler | Deterministic Python | `web/public/data/*.json`, `provenance.json` | Payload < 15 MB; zero NaN/Infinity; 100% hex-to-region keys |
| 4 Web app | Vite + React + TS + Canvas/WebGL | `web/` | `npm run build` clean |
| 5 Playwright audit | Playwright MCP (pinned) | `qa/screenshots/`, updated report | 0 console errors, 0 uncaught exceptions, 0 JSON 404s |

`docs/PHASE.txt` records the current phase. The Stop gate requires `npm run build` only when it is ≥ 4.

### 6.1 Phase 1 source changes (2026-11-29)

| Framework said | Phase 1 found | Change |
|---|---|---|
| Boundary ZIPs from www12.statcan.gc.ca | HTTP 403 (bot verification) for scripted clients | Use StatCan's ArcGIS REST service `geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files`, generalized server-side to 0.001° (~100 m) because full-resolution queries return HTTP 500. Adds the FSA layer for postal-code geocoding. |
| 17-10-0135-01 (CMA population) | Archived; 2016 boundaries; ends 2022 | Use **17-10-0148-01** (2021 boundaries, through 2025) |
| 27-10-0024-01 (BERD) | Archived; ends 2013 | Use **27-10-0341-01** (active) |
| 33-10-0304-01 (business counts) | December 2020 release | Use **33-10-1174-01** / **33-10-1176-01** (June 2026, national and CMA) |
| CMA + non-CMA GDP vs 36-10-0222-01 within ±2% | 36-10-0222-01 is expenditure-based (market prices); 36-10-0468-01 is basic prices. Not comparable. | Reconcile **within 36-10-0468-01**: CMA rows + non-CMA row = provincial row (2022: all within 0.002%) |
| CIHR grants as CSV | Published as XLSX per fiscal year | Download XLSX for 2021-22 to 2025-26 |
| — | NSERC Awards Data (`c1b0f627…`) and SSHRC Expenditures File (`b4e2b302…`) on open.canada.ca | Added (award files for fiscal 2021–2025) |
| OpenAlex API, no key | HTTP 401 without an API key (cursor paging needs a key) | Free key in untracked `.env` / `OPENALEX_API_KEY`, sent as a Bearer header |
| OpenAlex works grouped by institution | Cursor-paged `group_by` is key-ordered and truncates arbitrarily | Per-institution counts (`authorships.institutions.lineage`, 2021–2025, total and top-10% cited) for institutions with ≥ 10 works; smaller ones hold under 2% of output |
| USPTO PatentsView bulk | Old S3 bucket returns 403; moved to USPTO Open Data Portal, which needs an API key | Blocked pending a key |
| OECD REGPAT | Released on request | Blocked pending an access request |
| Atlas of AI sources (C6) | StatCan business AI-use tables | **33-10-1167-01** (use, Q2 2026), **33-10-1207-01** (plans, Q3 2026). Compute and talent sources still to identify. |
| Canada Research Chairs (C2) | No open.canada.ca dataset found | Still to identify |

## 9. Verification status of source claims

Phase 1 (2026-11-29). "Primary" means a test in `pipeline/verify/test_phase1_reconciliation.py` checks it against a downloaded file.

| Claim | Status |
|---|---|
| 13 PR/T, 76 ERs, 293 CDs, 41 CMAs, 111 CAs | **Confirmed, primary** (StatCan 2021 boundaries; the CMA/CA layer has 156 features because 4 cross provincial borders) |
| 16 canary cities land in the right province and CMA/CA | **Confirmed, primary** (Iqaluit is not a CMA/CA in 2021) |
| CMA + non-CMA GDP = provincial GDP | **Confirmed within 36-10-0468-01** to 0.0025% (rounding); test tolerance 0.01%. The framework's cross-table version is invalid (see §6.1) |
| 27-10-0359-01 released 21 Oct 2026; 27-10-0273-01 27 Nov 2025; 36-10-0468-01 4 Dec 2025 | **Confirmed, primary** (WDS cube metadata) |
| CVCA YTD Q3 2026: $4,301.6M, 397 deals, Ontario $2,205.0M, top four 97.49% | **Confirmed, primary** (CVCA public heat map; it is year-to-date, not Q3 alone) |
| 5 Global Innovation Clusters; 718 projects; 3,681 partners; $3.68B+ co-invested; $1.37B program funds | **Confirmed, primary** (ISED page) |
| GIC figures "as of 30 Sep 2026" | **Confirmed, primary**: the ISED page says "Last updated on September 30, 2026" |
| Bill C-15 royal assent 26 Mar 2026; SR&ED limit $3M → $6M; phase-out $15M–$75M | Confirmed by secondary sources (EY, BDO) and Parliament of Canada |
| Bill C-15: LCGE $1.25M; Class 44/46/50 expensing | Not checked |
| Karpathy usaciv build details; canadahex.ca bug list | Narrative only; not used as data |

## 10. Open items

1. Confirm the Canadian equivalents proposed in `CUSTOM_SPEC.md` (C2–C6) and choose the feedback target (C10).
2. Phase 2 adversarial audit re-checks every `"verified": true` entry in `pipeline/verify/golden_benchmarks.json` from raw files.
3. Provide a USPTO Open Data Portal key; request OECD REGPAT access.
4. Identify sources for Canada Research Chairs (C2) and AI compute/talent (C6).
5. Fix citation formatting in the source framework document; `[unknown_url]` entries are not sources.
