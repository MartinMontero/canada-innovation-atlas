# Atlas of Canadian Innovation — Specification

Status: **Phase 0 baseline.** Derived from the "Canadian Innovation Hex Map Framework" document. Figures cited there are not yet verified; see §9.

## 1. Purpose

A static, open-data web atlas that combines:

- the **diagnostic method** of atlasofinnovation.eu (0–100 percentile pipeline, break and disconnect rules), and
- the **equal-area 4X hex-map interface** of karpathy.ai/usaciv and canadahex.ca,

so a reader can move from national bottleneck diagnostics down to metropolitan tile yields.

## 2. Custom specification

`CUSTOM_SPEC.md` (the author's private Google Doc, exported as Markdown) was **not present** at Phase 0. The source Google Doc could not be retrieved. Until it is supplied, this file is the baseline, and any custom taxonomy, weights, or branding must be merged here in a dated override section (§2.1).

### 2.1 Overrides

_None recorded._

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

## 9. Verification status of source claims

Checked on 2026-11-29 against secondary sources. Primary confirmation still required.

| Claim | Status |
|---|---|
| Bill C-15 royal assent 26 Mar 2026; SR&ED limit $3M → $6M; phase-out $15M–$75M | Confirmed by EY, BDO, Parliament of Canada |
| Bill C-15: LCGE $1.25M; Class 44/46/50 expensing | Not checked |
| CVCA: $4,301.6M across 397 deals | Figures match, but they are **first nine months of 2026, not Q3 alone** |
| CVCA: Ontario $2,205.0M; top four provinces 97.49% | Not checked |
| Opus 5.5 pricing | Not relevant to the spec itself |
| 27-10-0359-01 release date (21 Oct 2026); 27-10-0273-01 (27 Nov 2025); GIC 718 projects as of 30 Sep 2026 | Not checked |
| Karpathy usaciv build details; canadahex.ca bug list | Narrative only; not used as data |

## 10. Open items

1. Supply `CUSTOM_SPEC.md` (or confirm none) and merge into §2.1.
2. Verify all `"verified": false` entries in `pipeline/verify/golden_benchmarks.json` against live StatCan / CVCA / ISED data in Phase 2.
3. Fix citation formatting in the source framework document; `[unknown_url]` entries are not sources.
