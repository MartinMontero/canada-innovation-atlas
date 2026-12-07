# Chain stages and new layers (build of 2026-11-30)

What each Track 1 stage measures, where every input comes from, and what is still waiting. Builders run in
`pipeline/builders/run_phase3.py` with no network access. Stage scores are mean peer percentiles (`score_pipeline.py`).

| Stage | Indicators | Source | Geography |
| --- | --- | --- | --- |
| Science | research works per 100k; top-10% cited share; **council grants per person**; **research chairs per 100k** | OpenAlex; NSERC/SSHRC/CIHR award files via the grant crosswalk ([GRANTS.md](GRANTS.md)) | CMA/CA, ER |
| Patents & IP | **patent applications per 100k by inventor home**; **domestic IP retention** (alarm) | CIPO patent data, snapshot 2024-10-11 | CMA/CA, ER; needs F10 |
| Startups | knowledge-intensive locations per 1,000; **business openings per 100 active** | 33-10-1176-01; 33-10-0270-01 (experimental) | CMA |
| Scale-up | VC per person (blocked at CMA, B4); **locations with 100+ employees per 10k** | CVCA; 33-10-1176-01 | CMA |
| International patents (lens, not scored) | PCT and EPO applications per 100k by inventor home | OECD REGPAT, August 2026 | CMA/CA, ER via census divisions |

The bold indicators are new in this build.

## Choices and substitutions

- **BIGS beneficiaries** and **high-growth density** were the framework's startup and scale-up indicators.
  StatCan publishes both for Canada only, and the high-growth table 33-10-0143-01 ends in 2013. They stay
  N/A, with that reason.
  - Startups now use business openings (33-10-0270-01). An opening is any month a business has employees
    after a month without them, so seasonal reopenings count. First-time entrants are not published for CMAs.
  - Scale-up uses locations with 100 or more employees. That is a **size** measure, not growth. The
    legend and notes say so.
- **Research chairs (C2):** Canada Research Chairs and Canada Excellence Research Chairs paid in 2024-25, as
  distinct award ids in the three councils' files. 2,277 of the 2,279 chairs are placed by host institution;
  INRS's 2 chairs are not, because INRS is a multi-site network.
- **Patents (replacing B1-B3):** CIPO applications filed 2017-2021, counted fractionally by inventor.
  - Each inventor is placed by postal code, using population-weighted postal areas (F10).
  - Retention is the share whose current owners (as of the 2024-10-11 snapshot) include a Canadian party,
    so a patent sold abroad after filing counts as leaked.
  - USPTO stays blocked. REGPAT now has its own layer (next item), but the Patents stage score still uses
    CIPO filings only.
- **International patents (REGPAT, 2026-12-07):** OECD REGPAT, August 2026 edition, registered from the
  owner's browser downloads (`pipeline/builders/regpat.py`). The lens is not part of any score.
  - PCT international applications by priority year 2019-2023 colour the map. EPO applications by priority
    year 2018-2022 appear in the inspector. Each window ends at the last complete priority year in this
    edition: Canadian counts halve in 2024 (PCT) and 2023 (EPO).
  - Counts use REGPAT's own fractions: an application is split among its inventors (`inv_share`), and an
    inventor's part among regions (`reg_share`).
  - REGPAT places Canadian inventors in census divisions. Each division is spread over CMAs/CAs and
    economic regions by where its 2021 population lives, using the same block points as F10
    (`data/processed/fsa/cd_weights.json`).
  - Inventors REGPAT could not regionalise (`CAZZZ`) are counted in `regpat_audit.json` and not placed.
  - Inventor names and addresses are read only while streaming the archives. They are never stored.
- **Federal reach (Track 2):** NRC-IRAP, Strategic Innovation Fund and Global Innovation Clusters
  commitments from Proactive Disclosure, deduplicated to each agreement's latest amendment (F6). BDC and the
  Canada Growth Fund are not in Proactive Disclosure.
- **Technology funding (C4):** Proactive Disclosure agreements that name AI or machine learning, quantum, or
  semiconductors (English or French), per person per year. "AI" counts only in capitals. The lens shows
  commitments and is not part of any score.
- **STEM workforce:** 2021 Census (98-10-0454-01). The share of workers in STEM occupations (NOC 2021
  category A), for every CMA and CA.
- **AI chairs (C6, AI talent):** Canada CIFAR AI Chairs from the roster on cifar.ca, saved from a browser
  because the site refuses automated clients (`pipeline/sources/atlas_of_ai.py`).
  - Owner rule (2026-12-06): a chair is placed at every Canadian university or research institute named on
    its card, matched through the same institution list as the research chairs, and counts once per place.
    A chair named in two metropolitan areas counts in both, so the areas add up to more than the roster.
  - Not places: companies, universities outside Canada, and institutes the list locates only to a province
    (Amii). Every chair still has at least one place. `data/processed/inputs/ai_chairs_audit.json` lists
    each affiliation left out and why.
  - The lens is not part of any score.

## F10: population-weighted postal areas

`pipeline/builders/fsa_weights.py` splits each postal area (FSA) across CMA/CAs and ERs by where people live.
It places every 2021 dissemination block's population at that block's representative point, then looks up
the FSA, CMA/CA and ER polygons the point falls in.

- **Populations:** the 2021 Geographic Attribute File (92-151-X), one row per block. Blank counts
  (incompletely enumerated Indian reserves and settlements) stay N/A, as in every 2021 census total.
- **Points:** the attribute table of the 2021 dissemination block cartographic boundary file
  (92-163-X2021001). It omits blocks entirely in coastal waters; those use their dissemination area's
  population-weighted point from the GAF.
- Statistics Canada's sites refuse automated clients, so the owner downloads both ZIPs in a browser and
  registers them with `python -m pipeline.sources.census_files <zip> <zip>`, which checks each file and
  records its hash in the manifest.
- Fallback: `pipeline/sources/population_points.py` (StatCan ArcGIS, which returned HTTP 504 from
  2026-11-30 to 12-02), with dissemination-area populations from 98-10-0015-01 split equally over blocks.

**Checks (2026-12-03 build):**
- Block populations sum to 36,991,981, the 98-10-0015-01 total.
- 99.88% of people are placed in an FSA.
- 1.1% of people fall in a different FSA than 98-10-0019-01, mostly between neighbouring FSAs.
- Yellowknife's X1A is 97.8% in the CA.

The patents, federal reach, technology funding and chain-diagnosis layers switch on when `fsa_audit.json`
shows at least 99% of the population placed. Below that, their metrics read "Not available", never zero.

## Display

STEM workforce, research chairs and AI chairs display now. Every new layer carries the caveat "independent re-audit
pending": the build's tests check these layers, but the fresh-context adjudication of SPEC §8 Phase 2 has
not been run on them yet.
