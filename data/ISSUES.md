# data/ISSUES.md

Log every HTTP 403/404, key requirement, or unresolved source failure here (see CLAUDE.md rule 4). Workers append to the log at the bottom; the status table is maintained by hand.

## Status (2026-11-29, end of Phase 1 run 1)

| Issue | Status | Resolution / what's needed |
|---|---|---|
| www12 boundary ZIPs return 403 (bot verification) | **Resolved** | Switched to StatCan ArcGIS REST service (official). Not worked around. |
| ArcGIS returns 500 on full-resolution polygons | **Resolved** | Server-side generalization 0.001° (~100 m), small pages |
| SSHRC CKAN links are `http://` | **Resolved** | Upgraded to HTTPS; earlier http files deleted and re-fetched |
| OpenAlex returns 401 without a key | **Resolved** | Key created 2026-11-29 via `POST /api-keys` (help.openalex.org/api/authentication), activated by the owner, stored in untracked `.env`, sent as `Authorization: Bearer` (never in URLs). |
| OpenAlex group_by truncated at 10,000 groups | **Resolved** | Cursor-paged group_by is key-ordered and includes foreign co-author institutions, so the cap dropped Canadian institutions (one with 72,637 works). Replaced by per-institution lineage counts for the ~2,185 institutions with ≥ 10 works 2021–25; truncated files deleted. |
| PatentsView bulk moved; old S3 returns 403 | **Open: needs owner** (optional now) | USPTO Open Data Portal needs a signed-in USPTO.gov account with MFA, four extra profile fields, and an API key activated in the portal (steps in docs/FOLLOW_UP_SOURCES.md row 5). Optional, since CIPO data below covers Canadian filings. |
| OECD REGPAT on request only | **Resolved** (2026-12-07) | The owner submitted OECD's form and downloaded the archives in a browser (the server answers 403 to scripts). All 40 archives are registered; REGPAT feeds the International patents layer (`pipeline/builders/regpat.py`). |
| Patents & IP retention (B1–B3) via CIPO | **Built (2026-11-30), waiting on F10** | `pipeline/builders/patents.py` (applications filed 2017–2021, by inventor postal code; retention by current owner). Earlier note: | CIPO open data (open.canada.ca `fe1dfbb9…`, snapshot 2024-10-11) has `PT_Interested_Party` with party type (inventor/owner), city, province, **postal code** and **country**, so Canadian-inventor patents by CMA and the domestic-retention share can be computed. Covers patents filed in Canada only. |
| CIPO host TLS chain | **Resolved** | `opic-cipo.ca` omits an intermediate certificate; `fetch.py` now verifies against the OS trust store via `truststore` (verification stays on). |
| City-level venture capital (B4) | **Deferred by owner** (2026-11-30) | VC stays at province level (CVCA). No open CMA-level source exists; the owner is contacting VCs directly. |
| Canada Research Chairs open dataset | **Resolved** (2026-11-30) | No roster dataset, but the NSERC, SSHRC and CIHR award files list every chair payment: 2,279 CRC + CERC in 2024-25 (`stage_inputs.py`, docs/STAGES.md) |
| StatCan ArcGIS dissemination-block layer (F10) | **Resolved via official files** (2026-12-03) | ArcGIS returned HTTP 504 on every request 2026-11-30 to 12-02. Replaced by two official StatCan files the owner downloaded in a browser and `pipeline.sources.census_files` registered (hashes in the manifest): the 2021 Geographic Attribute File 92-151-X (block populations) and the block cartographic boundary file 92-163-X2021001 (block representative points). Block populations sum to 36,991,981, equal to 98-10-0015-01; 99.88% placed in an FSA; 847 suppressed blocks stay N/A; 2 blocks (10 people) missing from the boundary file use their DA point. 1.1% of people fall in a different FSA than 98-10-0019-01, mostly between neighbouring FSAs. `population_points` stays as the fallback |
| BIGS beneficiaries, high-growth enterprises | **Canada only** | 33-10-0219/0221-01 and 33-10-0143-01 (ends 2013) have no regional rows; startup and scale-up stages use 33-10-0270-01 openings and 33-10-1176-01 locations with 100+ employees (docs/STAGES.md) |
| AI compute (Atlas of AI) | **Resolved, BC only** (2026-11-30) | 13 "Compute & Infrastructure" records from the BC AI Ecosystem Compass open dataset (bc-aicompass.ca/ecosystem.json, CC BY 4.0, credited on the map), each with source URL and check date. Shown as BC site markers, never as a national metric. |
| AI talent: Canada CIFAR AI Chairs | **Resolved 2026-12-06: pages saved, layer built** | cifar.ca refuses automated clients (HTTP 403). Not worked around: the roster was saved from the app's browser as `data/raw/cifar/chairs_p1.html` (https://cifar.ca/ai/canada-cifar-ai-chairs/) and `chairs_p2.html` (same URL with `?fwp_paged=2`); `pipeline.sources.atlas_of_ai` parses 148 chairs, as the page states. Placed by university and institute (owner rule, docs/STAGES.md). |
| AI compute / talent sources (Atlas of AI), earlier note | superseded | Business AI-use tables found (33-10-1167-01, 33-10-1207-01). No open list of AI compute sites exists; federal Sovereign AI Compute awards are only in news releases. Talent could come from CIFAR AI Chairs (cifar.ca roster, web page, not open data) or StatCan occupation tables. |
| Transient WDS 502s | Retry | Re-run Worker B; downloads are idempotent |
| ArcGIS emits some multi-shell areas as one Polygon (e.g. FSA B2G) | **Resolved by repair** | Raw geometry reads the extra shells as holes; `data/processed/boundaries/` rebuilds them. Never use raw boundaries for point-in-polygon. |
| Phase 2 open MAJORs N1, N2, F10, F5 | **N1, N2 closed; science layer displays** (2026-11-30). F10, F5 open | Independent re-audit, qa/VERIFICATION_REPORT.md §13–§15: "VERDICT: science layer may display". Fixes that got there: province-centroid institutions excluded (M3, Amii), top-10% share needs ≥ 500 works (M2, m5), government totals, HQ and coverage disclosures for CMAs and ERs (M1, m2, m6, m7). Remaining MINOR: m1, m3, m4 |
| B6: Cluster Beacon hub locations | **Resolved** (2026-11-30) | Head-office postal codes extracted from each cluster's own website (saved in `data/raw/clusters/`): DIGITAL V6E 3P3 (Vancouver), Protein Industries S4P 1Y1 (Regina), NGen L8P 0A1 (Hamilton), Scale AI H2S 3J9 (Montréal), Ocean A1C 5J9 (St. John's). Geocoded postal code → FSA → hex; no hand-entered coordinates. |
| GDP by CMA on older boundary vintages | **Flagged** | 36-10-0468-01 uses 2011/2016-vintage DGUIDs for 35 CMAs; 13 CMAs flagged (`gdp_boundary_flag`) where 2016→2021 boundary revision moved 2022 population by > 2%. |
| Land/region polygon disagreement at borders | **Resolved in builder** | 13 hexes at 60°N had an NT census division inside an AB/BC province polygon; ER/CD are now re-picked within the hex's province. |

## Log

- **2026-11-30T04:10:04+00:00 · A · Statistics Canada 2021 boundary files**: download failed after retries (HTTP 403 Forbidden)  
  URL: `https://www12.statcan.gc.ca/census-recensement/2021/geo/sip-pis/boundary-limites/files-fichiers/lpr_000b21a_e.zip`

- **2026-11-30T04:10:05+00:00 · A · Statistics Canada 2021 boundary files**: download failed after retries (HTTP 403 Forbidden)  
  URL: `https://www12.statcan.gc.ca/census-recensement/2021/geo/sip-pis/boundary-limites/files-fichiers/ler_000b21a_e.zip`

- **2026-11-30T04:10:05+00:00 · A · Statistics Canada 2021 boundary files**: download failed after retries (HTTP 403 Forbidden)  
  URL: `https://www12.statcan.gc.ca/census-recensement/2021/geo/sip-pis/boundary-limites/files-fichiers/lcd_000b21a_e.zip`

- **2026-11-30T04:10:05+00:00 · A · Statistics Canada 2021 boundary files**: download failed after retries (HTTP 403 Forbidden)  
  URL: `https://www12.statcan.gc.ca/census-recensement/2021/geo/sip-pis/boundary-limites/files-fichiers/lcma000b21a_e.zip`

- **2026-11-30T04:10:47+00:00 · C · OpenAlex institutions**: HTTPError: HTTP Error 401: Unauthorized  
  URL: `https://api.openalex.org/institutions`

- **2026-11-30T04:10:48+00:00 · C · OpenAlex works**: HTTPError: HTTP Error 401: Unauthorized  
  URL: `https://api.openalex.org/works?filter=institutions.country_code:ca,publication_year:2021-2025`

- **2026-11-30T04:10:49+00:00 · C · OpenAlex top10pct**: HTTPError: HTTP Error 401: Unauthorized  
  URL: `https://api.openalex.org/works?filter=institutions.country_code:ca,publication_year:2021-2025,citation_normalized_percentile.is_in_top_10_percent:true`

- **2026-11-30T04:12:27+00:00 · A · ArcGIS layer 0 (pr_2021)**: HTTPError: HTTP Error 500: Internal Server Error  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/0/query`

- **2026-11-30T04:13:17+00:00 · A · ArcGIS layer 2 (er_2021)**: HTTPError: HTTP Error 500: Internal Server Error  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/2/query`

- **2026-11-30T04:14:05+00:00 · A · ArcGIS layer 4 (cd_2021)**: HTTPError: HTTP Error 500: Internal Server Error  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/4/query`

- **2026-11-30T04:14:27+00:00 · A · ArcGIS layer 14 (fsa_2021)**: HTTPError: HTTP Error 500: Internal Server Error  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/14/query`

- **2026-11-30T04:17:12+00:00 · D · USPTO PatentsView (legacy S3)**: HTTP Error 403: Forbidden; bulk files moved to USPTO Open Data Portal (data.uspto.gov), which needs an API key  
  URL: `https://s3.amazonaws.com/data.patentsview.org/download/g_assignee_disambiguated.tsv.zip`

- **2026-11-30T04:17:12+00:00 · D · OECD REGPAT**: REGPAT is released on request via an OECD form; needs the owner to request access  
  URL: `https://www.oecd.org/en/data/datasets/oecd-patent-databases.html`

- **2026-11-30T04:21:24+00:00 · B · 33-10-1176-01**: metadata request failed: HTTPError: HTTP Error 502: Bad Gateway  
  URL: `https://www150.statcan.gc.ca/t1/wds/rest/getCubeMetadata`

- **2026-11-30T09:38:03+00:00 · D · CIPO patent data (open.canada.ca fe1dfbb9)**: download failed after retries (URLError: <urlopen error [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: unable to get local issuer certificate (_ssl.c:1032)>)  
  URL: `https://opic-cipo.ca/cipo/client_downloads/IP_Horizon_Resources/PT_Data_Dictionary.zip`

- **2026-11-30T16:26:31+00:00 · E · CIFAR AI Chairs**: curl failed: exit 22   
  URL: `https://cifar.ca/ai/canada-cifar-ai-chairs/`

- **2026-11-30T16:26:31+00:00 · E · CIFAR AI Chairs**: curl failed: exit 22   
  URL: `https://cifar.ca/ai/canada-cifar-ai-chairs/?fwp_paged=2`

- **2026-12-01T05:51:23+00:00 · F · StatCan ArcGIS (DA/DB/FSA/CMA layers)**: HTTP 504 Gateway Time-out on every layer, including objectIds=1,2 (service-wide outage at time of request); F10 block points to be fetched on retry  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-01T06:10:20+00:00 · F · ArcGIS dissemination blocks PRUID 11**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-01T06:17:49+00:00 · F · ArcGIS dissemination blocks PRUID 11**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-01T06:25:08+00:00 · F · ArcGIS dissemination blocks PRUID 11**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-01T06:34:25+00:00 · F · ArcGIS dissemination blocks PRUID 11**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-01T07:38:32+00:00 · F · ArcGIS dissemination blocks PRUID 10**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-01T07:44:14+00:00 · F · ArcGIS dissemination blocks PRUID 11**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-01T07:49:55+00:00 · F · ArcGIS dissemination blocks PRUID 12**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-01T07:55:37+00:00 · F · ArcGIS dissemination blocks PRUID 13**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-01T08:01:51+00:00 · F · ArcGIS dissemination blocks PRUID 24**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-01T08:07:33+00:00 · F · ArcGIS dissemination blocks PRUID 35**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-01T08:12:14+00:00 · F · ArcGIS dissemination blocks PRUID 46**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-01T08:17:56+00:00 · F · ArcGIS dissemination blocks PRUID 47**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-01T08:23:37+00:00 · F · ArcGIS dissemination blocks PRUID 48**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-03T02:59:07+00:00 · F · ArcGIS dissemination blocks PRUID 10**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-03T03:04:49+00:00 · F · ArcGIS dissemination blocks PRUID 11**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-03T03:10:30+00:00 · F · ArcGIS dissemination blocks PRUID 12**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-03T03:16:12+00:00 · F · ArcGIS dissemination blocks PRUID 13**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-03T03:21:53+00:00 · F · ArcGIS dissemination blocks PRUID 24**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-03T03:27:35+00:00 · F · ArcGIS dissemination blocks PRUID 35**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-03T03:33:16+00:00 · F · ArcGIS dissemination blocks PRUID 46**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-03T03:33:50+00:00 · F · ArcGIS dissemination blocks PRUID 10**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-03T03:38:58+00:00 · F · ArcGIS dissemination blocks PRUID 47**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-03T03:44:39+00:00 · F · ArcGIS dissemination blocks PRUID 48**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-03T03:50:21+00:00 · F · ArcGIS dissemination blocks PRUID 59**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-03T03:56:03+00:00 · F · ArcGIS dissemination blocks PRUID 60**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-03T04:00:44+00:00 · F · ArcGIS dissemination blocks PRUID 61**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-03T04:06:26+00:00 · F · ArcGIS dissemination blocks PRUID 62**: HTTPError: HTTP Error 504: Gateway Time-out  
  URL: `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query`

- **2026-12-03T04:16:34+00:00 · F · Statistics Canada, 2021 Census Geographic Attribute File (92-151-X)**: owner download rejected: 2021_92-151_X.zip: expected columns missing: ['DBUID_IDIDU', 'DBPOP2021_IDPOP2021', 'DAUID_ADIDU', 'DARPLAMX_ADLAMX', 'DARPLAMY_ADLAMY'] (checker bug: the header is quoted and was split naively; fixed, and the same file was accepted on re-run at 04:17)  
  URL: `https://www12.statcan.gc.ca/census-recensement/2021/geo/aip-pia/attribute-attribs/index2021-eng.cfm?year=2021`

- **2026-12-03T08:37:58+00:00 · policy_docs · NRC IRAP page**: HTTP 403 for automated requests (also FR page and nrc.canada.ca/en root); not bypassed. Replacement: IRAP description from the NRC Grants and Contributions record on open.canada.ca (a828eab4-5449-4ae5-a92f-e33b09da6934, OGL-Canada).  
  URL: `https://nrc.canada.ca/en/support-technology-innovation/about-nrc-industrial-research-assistance-program`

- **2026-12-03T08:37:58+00:00 · policy_docs · ISED Strategic Innovation Fund FR page**: HTTP 404. The EN URL redirects to the Strategic Response Fund page; its hreflang=fr alternate https://ised-isde.canada.ca/site/isde/fr/programmes-initiatives/fonds-reponse-strategique is used instead.  
  URL: `https://ised-isde.canada.ca/site/strategic-innovation-fund/fr`

- **2026-12-06T13:40:00+00:00 · policy_docs · NRC IRAP page (EN, FR)**: built-in browser reached a Cloudflare "Verify you are human" checkbox; Claude may not complete a CAPTCHA, so nothing was saved. Owner action listed in docs/FOLLOW_UP_SOURCES.md rows 1-2.  
  URL: `https://nrc.canada.ca/en/support-technology-innovation/about-nrc-industrial-research-assistance-program`

- **2026-12-06T13:45:00+00:00 · policy_docs · ISED Strategic Innovation Fund FR page**: `https://ised-isde.canada.ca/site/fonds-strategique-innovation/fr` HTTP 503 (site maintenance page); `.../strategic-innovation-fund/fr` still 404; EN still redirects to the Strategic Response Fund page. Retry later.  
  URL: `https://ised-isde.canada.ca/site/fonds-strategique-innovation/fr`

- **2026-12-06T23:30:00+00:00 · policy_docs · NRC IRAP page (EN, FR) — resolved**: the owner ticked the Cloudflare check in the app's browser; Claude then saved each rendered page's title, dcterms meta tags and `<main>` element. Files `data/raw/policy/irap/en-about-nrc-industrial-research-assistance-program.html` and `fr-propos-programme-daide-recherche-industrielle-cnrc.html`, both registered in data/manifest.json and in the corpus. The open.canada.ca description stays in the corpus as well.  
  URL: `https://nrc.canada.ca/fr/soutien-linnovation-technologique/propos-programme-daide-recherche-industrielle-cnrc`

- **2026-12-07T01:11:33+00:00 · E · CIFAR AI Chairs — pages saved**: both roster pages opened in the app's browser with no human check. Claude saved each page's title, the FacetWP settings script (`total_rows` 148) and every chair card (100 + 48), indentation trimmed, SHA-256 checked between the page and the file. The parser in `pipeline/sources/atlas_of_ai.py` dropped every chair's country (a card ended at the first four closing `</div>` tags); fixed and tested. 148 chairs parsed. The AI talent layer stays hidden until placement is decided.  
  URL: `https://cifar.ca/ai/canada-cifar-ai-chairs/`

- **2026-12-07T02:04:55+00:00 · D · OECD REGPAT**: the dataset page URL logged earlier now returns HTTP 404. The current page is https://www.oecd.org/en/data/datasets/intellectual-property-statistics.html; its access form (https://forms.office.com/r/1tUjVJUdu6) covers REGPAT and four other patent datasets (August 2026 edition). The form needs the owner's personal details and shows a login for a password-protected server on its last page, so the owner submits it and downloads the files. Steps in docs/FOLLOW_UP_SOURCES.md row 4.  
  URL: `https://forms.office.com/r/1tUjVJUdu6`

- **2026-12-07T02:11:26+00:00 · D · USPTO Open Data Portal**: `https://data.uspto.gov/apis/getting-started` now redirects to the portal home page. Since 2026-06-18 every portal page, including the FAQ (`/support/faq`) and the registration page (`/support/universal-registration`), shows only a sign-in notice to visitors who are not signed in. The notice says a USPTO.gov account with multi-factor authentication is required; since 2026-08-18 the profile needs four more fields (keys without them were deactivated on 2026-10-08); the key is activated on the portal's Manage API Key page (`https://data.uspto.gov/apikey`). The account is personal, so the owner creates it. Steps in docs/FOLLOW_UP_SOURCES.md row 5.  
  URL: `https://account.uspto.gov/profile/create-account`

- **2026-12-07T02:16:40+00:00 · owner · StatCan custom business-dynamics table**: `https://www.statcan.gc.ca/en/services/custom` still returns HTTP 503 ("technical difficulties"). The current route loads: Customized products and services → Statistical Information Services (custom tables), contacted through the general enquiries form `https://www.statcan.gc.ca/en/reference/refcentre/form` or infostats@statcan.gc.ca. No price or turnaround is published. Draft request in docs/STATCAN_CUSTOM_REQUEST.md; the owner sends it. Innovation Chain stays hidden until the table arrives.  
  URL: `https://www.statcan.gc.ca/en/customized-products-services/statistical-information-services`

- **2026-12-07T02:27:06+00:00 · owner · CAIN directory permission**: CAIN's Terms of Service (v1.0, effective 2026-08-28, read again 2026-12-06) forbid automated bulk extraction, redistribution and AI training or fine-tuning without written permission (section 3), and require it for republishing substantial portions (section 5). The atlas has not read or copied the directory. Draft permission e-mail in docs/CAIN_PERMISSION_REQUEST.md; the owner sends it to hello@cainetwork.ca.  
  URL: `https://cainetwork.ca/terms`

- **2026-12-07T02:32:16+00:00 · owner · Planning Google Doc — resolved**: read through the Google Drive connector. The doc holds the text of the atlasofinnovation.eu launch post; last modified 2026-11-30T02:38:13Z. CUSTOM_SPEC.md matches it; one wording error fixed in its item 3 (EIC Accelerator programme companies, not accelerator companies).  
  URL: `https://docs.google.com/document/d/1MyR0fYidaXRnD_JoqjvJcKesxj7R5hvO_tCGXzAFHQI`

- **2026-12-07T02:34:59+00:00 · policy_docs · Strategic Innovation Fund pages, retried**: FR `https://ised-isde.canada.ca/site/fonds-strategique-innovation/fr` still HTTP 503 (maintenance page, also in the app's browser); `.../strategic-innovation-fund/fr` still 404; EN still 301 to the Strategic Response Fund page. Resolved the open question: ISED's SRF FAQ (date modified 2025-10-14) says "The SRF replaces the Strategic Innovation Fund (SIF)". No substitute content; the corpus keeps the SRF landing pages.  
  URL: `https://ised-isde.canada.ca/site/ised/en/programs-and-initiatives/strategic-response-fund/frequently-asked-questions`

- **2026-12-07T02:49:52+00:00 · B · 33-10-1176-01 metadata — resolved**: retried `getCubeMetadata` for productId 33101176: HTTP 200, status SUCCESS, releaseTime 2026-08-14T08:30, cubeEndDate 2026-01-01, current. The 2026-11-30 502 was transient; `data/raw/statcan/_cube_metadata.json` (fetched 2026-12-01T05:59:15Z) already holds this metadata and matches the live answer. Nothing re-downloaded.  
  URL: `https://www150.statcan.gc.ca/t1/wds/rest/getCubeMetadata`

- **2026-12-07T04:33:57+00:00 · D · OECD REGPAT archives**: the owner submitted the OECD form; its file list links 50 files under `https://webfs-sti.oecd.org/files/STI-PIE/IP_DATA/2026_2/`. With the project's User-Agent, all 40 `.7z` archives and `REGPAT_REGIONS_US.TXT` answer HTTP 403; the other 9 files (documentation PDFs and `REGPAT_REGIONS.txt`) answer 200 and are saved to `data/raw/oecd/` and registered. No retry with a disguised client. Owner to download the REGPAT archives in a browser, or ask sti.microdatalab@oecd.org.  
  URL: `https://webfs-sti.oecd.org/files/STI-PIE/IP_DATA/2026_2/OECD_REGPAT_202608/202608_EPO_Inv_reg.7z`

- **2026-12-07T05:01:20+00:00 · D · OECD archives, batch 1 registered**: the owner downloaded 26 archives in a browser (OECD Triadic Patent Families: 10; OECD Citations: 16; 8.85 GB). Each passed the 7z signature and start/end header CRC checks and is registered under `data/raw/oecd/` with OECD's citation (`pipeline.sources.oecd_files`). REGPAT, HAN and Patent Quality archives are still to come.  
  URL: `https://webfs-sti.oecd.org/files/STI-PIE/IP_DATA/2026_2/`

## 2026-12-07T05:15:12Z — Worker D — OECD batch 2 registered; browser-saved region lists are re-encoded

- The owner downloaded the remaining 14 archives in a browser: REGPAT (8), HAN (4) and Patent Quality (2). All passed the 7z start and end header CRC checks and are registered under `data/raw/oecd/`. All 40 archives in OECD's August 2026 file list are now registered.
- `REGPAT_REGIONS_US.TXT` (https://webfs-sti.oecd.org/files/STI-PIE/IP_DATA/2026_2/OECD_REGPAT_202608/REGPAT_REGIONS_US.TXT) is registered: 3,145 regions, 5 fields.
- Both browser-saved region lists are re-encoded. A UTF-8 byte-order mark was added, and the text was decoded as Windows-1252 and saved again as UTF-8, so "ñ" reads "Ã±". This affects 1 row of the US list and 410 rows of `REGPAT_REGIONS.txt`. The project's own server copy of `REGPAT_REGIONS.txt` (HTTP 200, 2026-12-07) has no such damage and the same 5,733 regions, so it stays registered and the browser copy is not used. The US list is kept as saved; its manifest note says names must be repaired before display. No figures are affected.
