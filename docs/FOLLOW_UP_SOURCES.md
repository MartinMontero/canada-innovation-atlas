# Sources to follow up

Everything the atlas or "Ask the atlas" could not reach, read or verify, as of 2026-12-06.
Each row says what was tried, what came back, and the next step, with direct links.
Nothing here is filled with substitute numbers. Missing sources stay missing until they are fetched and registered.
The running log of failures is [data/ISSUES.md](../data/ISSUES.md).

## Needs the owner (a person must act)

| # | Source | What happened | What to do |
|---|---|---|---|
| 1 | **NRC IRAP page, English**<br>https://nrc.canada.ca/en/support-technology-innovation/about-nrc-industrial-research-assistance-program | **Resolved 2026-12-06.** Python fetch: HTTP 403. The owner ticked the Cloudflare human check in the app's browser; Claude then saved the page's title, date tags and `<main>` to `data/raw/policy/irap/en-about-nrc-industrial-research-assistance-program.html` (manifest and preservation record updated). It is in the corpus alongside the open.canada.ca description. | None. The page's own date modified is 2023-12-20. |
| 2 | **NRC IRAP page, French**<br>https://nrc.canada.ca/fr/soutien-linnovation-technologique/propos-programme-daide-recherche-industrielle-cnrc | **Resolved 2026-12-06.** Same protection as row 1, cleared the same way after the owner ticked the check again. Saved to `data/raw/policy/irap/fr-propos-programme-daide-recherche-industrielle-cnrc.html` (manifest and preservation record updated); two passages in the corpus and the search index. | None. The page's own date modified is 2023-12-20. |
| 3 | **Canada CIFAR AI Chairs roster**<br>https://cifar.ca/ai/canada-cifar-ai-chairs/ and https://cifar.ca/ai/canada-cifar-ai-chairs/?fwp_paged=2 | **Pages saved 2026-12-06.** cifar.ca refuses automated clients (HTTP 403), but both pages opened in the app's browser without a check. Claude saved the title, the `total_rows` script and every chair card to `data/raw/cifar/chairs_p1.html` and `chairs_p2.html` (manifest and preservation record updated). `pipeline.sources.atlas_of_ai` parses 148 chairs, matching the page's total. A parser bug that dropped every chair's country was fixed (test `pipeline/verify/test_atlas_of_ai.py`). Your Bowmark export `cifar_ai_chairs.csv` (148 rows) is not needed as a source; it can serve as a cross-check. | **Layer built 2026-12-06.** Owner rule: a chair is placed at each Canadian university and institute on its card, counted once per place ([docs/STAGES.md](STAGES.md)). The AI chairs lens now displays. Optional: a city for Amii in the institution list would let Amii count as a place; today its chairs are placed by their universities. |
| 4 | **OECD REGPAT** (regional patent data)<br>https://www.oecd.org/en/data/datasets/oecd-patent-databases.html | Released only on request through an OECD form. | Submit the access request. Optional: CIPO data already covers patents filed in Canada. |
| 5 | **USPTO Open Data Portal** (PatentsView bulk files moved here)<br>https://data.uspto.gov/apis/getting-started | Old S3 location returns 403. The new portal needs an API key tied to a USPTO.gov account with MFA. | Create the account and key if US patents are wanted. Optional. |
| 6 | **Custom Statistics Canada regional business-dynamics table** (from the research framework, section 13) | No public CMA/CA source gives employer-enterprise births, eligible enterprise stock and high-growth counts on one geography and window. The Innovation Chain stays hidden until this exists. | Request a custom tabulation from Statistics Canada. The link https://www.statcan.gc.ca/en/services/custom is not verified: statcan.gc.ca answered HTTP 503 ("technical difficulties") on 2026-12-06. |
| 7 | **CAIN data** | Needs written permission from the data holder before use. | Obtain written permission, then register the files. |
| 8 | **Owner's planning Google Doc** "Planning for a Canadian atlas of innovation" (Drive file `1MyR0fYidaXRnD_JoqjvJcKesxj7R5hvO_tCGXzAFHQI`) | The research framework (2026-12-06) says its session could not fetch the document and relied on `CUSTOM_SPEC.md`. | Confirm `CUSTOM_SPEC.md` still matches the document: https://docs.google.com/document/d/1MyR0fYidaXRnD_JoqjvJcKesxj7R5hvO_tCGXzAFHQI |
| 9 | **Workers AI data retention** | **Resolved 2026-12-06.** Cloudflare's Workers AI data-usage page (last updated 2026-10-16) states zero data retention for standard inference requests and no training on customer content: https://developers.cloudflare.com/workers-ai/platform/data-usage/. The Ask Worker stores no question or answer (no AI Gateway, no logging; Vectorize and D1 hold only the published corpus). | None. Re-check if AI Gateway or logging is ever added. |

## Retry later (site errors, no person needed)

| # | Source | What happened | What to do |
|---|---|---|---|
| 10 | **Strategic Innovation Fund, French**<br>https://ised-isde.canada.ca/site/fonds-strategique-innovation/fr | 2026-12-06 through Bowmark: HTTP 503, "temporarily offline while we carry out urgent maintenance". The original URL https://ised-isde.canada.ca/site/strategic-innovation-fund/fr returns 404. | Retry. Until then the corpus uses the official French alternate of the page the English link now redirects to (Strategic Response Fund): https://ised-isde.canada.ca/site/isde/fr/programmes-initiatives/fonds-reponse-strategique |
| 11 | **Strategic Innovation Fund, English**<br>https://ised-isde.canada.ca/site/strategic-innovation-fund/en | Redirects to the Strategic Response Fund page (checked 2026-12-03 and 2026-12-06). A separate current SIF page was not found; the web search to look for one was refused (search engine bot check). | Confirm whether SIF still has its own page or has been folded into the Strategic Response Fund. |
| 12 | **StatCan 33-10-1176-01 metadata** (WDS `getCubeMetadata`) | HTTP 502 once (2026-11-30). | Re-run `pipeline.sources.run_phase1`; downloads are idempotent. |

## Not verified yet (the work exists, the check does not)

| # | Item | Status |
|---|---|---|
| 13 | Ask the atlas live evaluation (40 questions, two models) | See `web/worker/eval/README.md`. The model choice and `MIN_SCORE` are defaults until it runs and a person reads every answer. |
| 14 | Independent audit of the Ask checker | Open false-pass classes are listed in `qa/VERIFICATION_REPORT.md` §16.1 and `docs/CHAT.md` "Known limits". |
| 15 | Audit findings C1, M1–M9 on the four layers shown since commit e5b6a4e | Recorded in `qa/audit/`; the decision to hide or keep those layers is open. |
| 16 | Golden benchmarks marked `"verified": false` | `pipeline/verify/golden_benchmarks.json`. Targets only, not confirmed figures. |

## Your research files (2026-12-06)

- `Canada Innovation Atlas Research.zip`: the analytical framework. It recommends a strict complete-core chain, a separate Federal Reach per instrument, and five separate AI layers. It agrees with the current layer gates and asks for nothing to be relaxed. Its section 13 roadmap and section 15 decisions need your rulings before any builder changes.
- `scoutmontero-atlas-data.zip`: Bowmark exports read 2026-12-03. The Canada files are `cifar_ai_chairs.csv` (row 3 above), `canada_research_chairs.csv` (2,003 rows) and `canada_excellence_research_chairs.csv` (34 rows). The atlas currently counts chairs from the tri-agency award files (2,279 CRC + CERC payments in 2024-25). The roster exports could serve as a cross-check, but they are not yet registered. The Mexico files (SNII, SECIHTI, IMPI, ECI) are outside this atlas's scope and are not used.
