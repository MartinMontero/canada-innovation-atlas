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
| PatentsView bulk moved; old S3 returns 403 | **Open: needs owner** | USPTO Open Data Portal API key |
| OECD REGPAT on request only | **Open: needs owner** | Submit OECD access request |
| Canada Research Chairs open dataset | **Open** | No open.canada.ca dataset found; source still to identify |
| AI compute / talent sources (Atlas of AI) | **Open** | Business AI-use tables found (33-10-1167-01, 33-10-1207-01); compute and talent still to identify |
| Transient WDS 502s | Retry | Re-run Worker B; downloads are idempotent |
| ArcGIS emits some multi-shell areas as one Polygon (e.g. FSA B2G) | **Resolved by repair** | Raw geometry reads the extra shells as holes; `data/processed/boundaries/` rebuilds them. Never use raw boundaries for point-in-polygon. |
| Phase 2 open MAJORs N1, N2, F10, F5 | **N1, N2 implemented (pending re-audit); F10, F5 open** | See docs/SPEC.md §5.8 and qa/VERIFICATION_REPORT.md §10 |
| B6: Cluster Beacon hub locations | **Blocked** | The five ISED cluster pages name no location; no primary source yet. Beacons are emitted as blocked, and no city is hand-entered. |
| GDP by CMA on older boundary vintages | **Flagged** | 36-10-0468-01 uses 2011/2016-vintage DGUIDs for 34 CMAs; 13 CMAs flagged (`gdp_boundary_flag`) where 2016→2021 boundary revision moved 2022 population by > 2%. |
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
