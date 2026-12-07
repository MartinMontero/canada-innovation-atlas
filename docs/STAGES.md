# Chain stages and new layers (build of 2026-11-30)

What each Track 1 stage measures, where every input comes from, and what is still waiting. Builders run in
`pipeline/builders/run_phase3.py` with no network access. Stage scores are mean peer percentiles (`score_pipeline.py`).

| Stage | Indicators | Source | Geography |
| --- | --- | --- | --- |
| Science | research works per 100k; top-10% cited share; **council grants per person**; **research chairs per 100k** | OpenAlex; NSERC/SSHRC/CIHR award files via the grant crosswalk ([GRANTS.md](GRANTS.md)) | CMA/CA, ER |
| Patents & IP | **patent applications per 100k per year by inventor address**; **Canadian-owned share** (the leakage alarm cannot be assessed with these data) | CIPO patent data, snapshot 2024-10-11 | CMA/CA, ER; needs F10 |
| Startups | knowledge-intensive locations per 1,000; **business openings per 100 active** | 33-10-1176-01; 33-10-0270-01 (experimental) | CMA |
| Scale-up | VC per person (blocked at CMA, B4); **locations with 100+ employees per 10k, excluding NAICS 61, 62 and 91** | CVCA; 33-10-1176-01 | CMA |
| International patents (lens, not scored) | PCT and EPO applications per 100k by inventor address | OECD REGPAT, August 2026 | CMA/CA, ER via census divisions |

The bold indicators are new in this build.

## Choices and substitutions

- **BIGS beneficiaries** and **high-growth density** were the framework's startup and scale-up indicators.
  StatCan publishes both for Canada only, and the high-growth table 33-10-0143-01 ends in 2013. They stay
  N/A, with that reason.
  - Startups now use business openings (33-10-0270-01). An opening is any month a business has employees
    after a month without them, so seasonal reopenings count. First-time entrants are not published for CMAs.
  - Scale-up uses locations with 100 or more employees. That is a **size** measure, not growth. The
    legend and notes say so. Education (NAICS 61), health care and social assistance (62) and public
    administration (91) are left out (audit M7, `qa/VERIFICATION_REPORT.md` §17). Schools, hospitals and
    government offices made up 35-50% of these locations in some capitals and changed 7 of 41 diagnoses.
- **Research chairs (C2):** Canada Research Chairs and Canada Excellence Research Chairs paid in 2024-25, as
  distinct award ids in the three councils' files. 2,277 of the 2,279 chairs are placed by host institution;
  INRS's 2 chairs are not, because INRS is a multi-site network.
- **Patents (replacing B1-B3):** CIPO applications filed 2017-2021, counted fractionally by inventor.
  - Each inventor is placed by postal code, using population-weighted postal areas (F10). The code is the
    inventor's address on file, often a workplace (employer, university or agent), so the label says
    "address", not "home". Postal areas with no residents use the fallback below.
  - The **Canadian-owned share** is the share whose current owners (2024-10-11 snapshot) include a Canadian
    party. It mostly reflects who filed: 1.9% of applications with a Canadian applicant passed to foreign
    owners after filing. That share is shown separately as "transferred abroad after filing" (audit M3).
  - The "Patents leaking abroad" diagnosis (patents > 60, owned share < 40) cannot be assessed with CIPO
    data. The owned share runs from about 80 to 100 among the 41 CMAs, and patents filed only abroad are not
    in the data. `score_pipeline.IP_LEAKAGE_ASSESSABLE` stays false until a source with foreign filings and
    assignments is added.
  - The displayed value is an annual mean of fractional applications per 100k (2017-2021), labelled so (M4).
- **Postal areas with no residents (audit M1):** `fsa_fallback.py` places them, for patents and federal
  funding only.
  - An FSA with a 2021 boundary polygon (H4T, L4V) is split by area.
  - One without a polygon (M5K, M5X, M7A, V7X, H4Z, …) is placed by the city its own records name. It needs
    at least 3 records and 80% agreement, matched to one 2021 census subdivision in the Geographic
    Attribute File.
  - The place must also hold residents of the same postal district (or letter), which rejects mistyped
    codes.
  - The audits report what was placed this way (`fractions_located_by_fallback`, `dollars_placed_by_fallback`).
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
  - SIF agreements are named by stream ("SIF Stream 1- R&D", "FIS Volet", "FSI Volet"). Until audit C1 the
    pattern matched none of them, so $6,968.6M was missing.
  - A place with no disclosed agreement of a kind shows 0 with a note, on both funding lenses (audit M6).
    Proactive Disclosure lists agreements over $25k.
  - Agreements are placed at the recipient's postal code. That is often a head office (IBM in Markham,
    NextStar in Toronto) or a national pass-through organisation (cluster organisations, CIFAR, Mitacs, the
    Digital Research Alliance, CMC).
  - Each place's inspector shows the largest single agreement's share and the pass-through share. The
    value's note says so when one agreement is more than half the total (audit M5). Nothing is removed.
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
