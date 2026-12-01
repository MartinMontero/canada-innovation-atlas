# Chain stages and new layers (build of 2026-11-30)

What each Track 1 stage measures, where every input comes from, and what is still waiting. Builders run in
`pipeline/builders/run_phase3.py` with no network access. Stage scores are mean peer percentiles (`score_pipeline.py`).

| Stage | Indicators | Source | Geography |
| --- | --- | --- | --- |
| Science | research works per 100k; top-10% cited share; **council grants per person**; **research chairs per 100k** | OpenAlex; NSERC/SSHRC/CIHR award files via the grant crosswalk ([GRANTS.md](GRANTS.md)) | CMA/CA, ER |
| Patents & IP | **patent applications per 100k by inventor home**; **domestic IP retention** (alarm) | CIPO patent data, snapshot 2024-10-11 | CMA/CA, ER; needs F10 |
| Startups | knowledge-intensive locations per 1,000; **business openings per 100 active** | 33-10-1176-01; 33-10-0270-01 (experimental) | CMA |
| Scale-up | VC per person (blocked at CMA, B4); **locations with 100+ employees per 10k** | CVCA; 33-10-1176-01 | CMA |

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
  - USPTO and REGPAT stay blocked, so Canadians who file only abroad are not counted.
- **Federal reach (Track 2):** NRC-IRAP, Strategic Innovation Fund and Global Innovation Clusters
  commitments from Proactive Disclosure, deduplicated to each agreement's latest amendment (F6). BDC and the
  Canada Growth Fund are not in Proactive Disclosure.
- **Technology funding (C4):** Proactive Disclosure agreements that name AI or machine learning, quantum, or
  semiconductors (English or French), per person per year. "AI" counts only in capitals. The lens shows
  commitments and is not part of any score.
- **STEM workforce:** 2021 Census (98-10-0454-01). The share of workers in STEM occupations (NOC 2021
  category A), for every CMA and CA.

## F10: population-weighted postal areas

`pipeline/sources/population_points.py` downloads a representative point for each 2021 dissemination block
from StatCan's ArcGIS service. `pipeline/builders/fsa_weights.py` then splits each postal area (FSA) across
CMA/CAs and ERs by where people live. Dissemination-area populations come from 98-10-0015-01, and each area's
population is divided equally among its blocks. The result is checked against the FSA totals in
98-10-0019-01 and against Yellowknife's X1A.

**Status:** on 2026-11-30 the ArcGIS service returned HTTP 504 on every layer (see data/ISSUES.md). As soon
as `population_points` completes, run `run_phase3`; nothing else needs to change.

- The patents, federal reach, technology funding and chain-diagnosis layers switch on by themselves when
  `fsa_audit.json` shows at least 99% of the population placed.
- Until then their metrics read "Not available", never zero.

## Display

STEM workforce and research chairs display now. Every new layer carries the caveat "independent re-audit
pending": the build's tests check these layers, but the fresh-context adjudication of SPEC §8 Phase 2 has
not been run on them yet.
