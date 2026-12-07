# CLAUDE.md — Atlas of Canadian Innovation

Advisory instructions for Claude Code. Deterministic enforcement lives in `.claude/settings.json` and `.claude/hooks/`. If this file and a hook disagree, the hook wins.

Full specification: [docs/SPEC.md](docs/SPEC.md). Read it before any pipeline or UI work.

## Non-negotiable rules

1. **Never invent, mock, hardcode, or fabricate statistics.** Every displayed or stored figure must trace to a raw file in `data/raw/` with provenance metadata: `source_url`, `table_id`, `data_year`, `fetched_at`, `is_estimated`.
2. **No placeholder data in JSON.** Do not write mock, placeholder, dummy, or fake values into `data/` or `web/public/data/`. The PostToolUse hook rejects them, but do not rely on the hook to catch intent.
3. **Missing data is N/A, not zero.** Suppressed or unavailable cells are excluded from composite averages. Never zero-fill.
4. **If an endpoint returns HTTP 403/404 or requires a key:** stop that worker, log the exact failure in `data/ISSUES.md`, look for the official mirror (open.canada.ca, StatsCan `getAllCubesListLite`), and never substitute numbers.
5. **Use exact "Total -" row matching** for StatsCan CSVs (see `pipeline/sources/statcan_parse.py`). Never use `startswith("Total")`.
6. **Imputed values are flagged.** Any imputed figure (for example CA GDP apportioned from provincial residuals) must carry `is_estimated: true` and render with a `≈` prefix.
7. **Send a descriptive User-Agent** on every HTTP request. StatsCan blocks the default Python UA. Use a generic client name; do not put personal details in headers.

## Phase discipline

- The build has phases 0–5 (SPEC §8). `docs/PHASE.txt` holds the current phase number.
- Do not write UI, hex renderer, or visual assets until Phases 0–2 pass: `pytest pipeline/verify/` green, golden benchmarks reconciled, and `qa/VERIFICATION_REPORT.md` shows 0 critical failures.
- Phase 3+ work does not start until Phase 2's gate passes.
- Bump `docs/PHASE.txt` only when that phase's exit criteria are met, and say so in the commit message.

## Verification expectations

- Golden benchmarks in `pipeline/verify/golden_benchmarks.json` are **targets to check against live sources**, not truths. Entries marked `"verified": false` have not been confirmed against primary data yet. Do not present them as confirmed.
- When citing a figure in prose, state its vintage (for example "YTD first nine months 2026" rather than "Q3 2026").
- Do not repeat third-party statistics without a primary source. Unresolved `[unknown_url]`-style citations are not sources.

## Code conventions

- Pipeline: pure Python. Standard library first; `pyproj` and `shapely` only where equal-area projection and polygon joins need them.
- Each source script writes raw downloads to `data/raw/`, appends an entry to `data/manifest.json` (URL, status, SHA-256, vintage), and never overwrites a file without recording the change.
- Builders read only `data/raw/` and `data/processed/`. They never read from the network.
- Frontend (Phase 4+): Vite + React + TypeScript, reading precompiled JSON from `web/public/data/`. No backend, no runtime API keys.
  One owner-approved exception: the Cesium ion token for the 3D globe view (read-only scope, restricted to the site URLs, kept in git-ignored `web/.env.local`, loaded only by the lazy globe chunk; never commit or print it). See [docs/CESIUM.md](docs/CESIUM.md).
  Second owner-approved exception (2026-12-03): an "Ask the atlas" chat backend as a Cloudflare Worker, retrieval-augmented over the atlas's own published data and docs, modelled on AbandonaBA's production path. Cloudflare bindings only (Workers AI, Vectorize, D1, KV, rate limiter), no third-party API keys. It must not invent figures: every number in an answer has to come from a retrieved source and is checked before display; when retrieval or the check fails it shows sources only. No logging of questions or answers.
- Bilingual names: keep official French names (Montréal, Capitale-Nationale, Montérégie) unchanged in the data.

## Commands

```powershell
python -m venv .venv; .venv\Scripts\python -m pip install -r requirements-dev.txt   # one-time setup
.venv\Scripts\python -m pipeline.sources.run_phase1   # Phase 1: all four workers in parallel (add --skip-openalex without a key)
.venv\Scripts\python -m pipeline.sources.openalex_cma   # OpenAlex distinct works per CMA/CA and ER (network + key)
.venv\Scripts\python -m pipeline.sources.census_files <zip> <zip>   # F10: register owner-downloaded 92-151-X and 92-163-X2021001 ZIPs (no network)
.venv\Scripts\python -m pipeline.sources.oecd_files <7z> <7z>   # OECD patent archives the owner downloaded in a browser (server answers 403 to scripts; no network)
.venv\Scripts\python -m pipeline.sources.population_points   # F10 fallback: 2021 dissemination-block points, StatCan ArcGIS (network)
.venv\Scripts\python -m pipeline.sources.cipo_patents        # CIPO patent tables, snapshot 2024-10-11 (network)
.venv\Scripts\python -m pipeline.builders.regpat           # OECD REGPAT inventors by region (no network; needs a 7z reader, first run ~10 min)
.venv\Scripts\python -m pipeline.builders.run_phase3    # Phase 3: repaired boundaries, hex grids, metrics, scores, web bundle (no network)
.venv\Scripts\python -m pipeline.builders.preservation --check   # re-verify fixity of data/raw and the published bundle (docs/PRESERVATION.md)
.venv\Scripts\python -m pipeline.sources.policy_docs          # Ask: fetch approved policy documents (network)
.venv\Scripts\python -m pipeline.builders.chat_corpus         # Ask: policy passages + corpus (no network; runs in run_phase3)
cd web; npx wrangler dev -c worker/wrangler.indexer.jsonc --port 8788 --ip 127.0.0.1   # Ask: local indexer (owner's Cloudflare login; routes need header X-Atlas-Indexer: 1; isLocal is a hostname check only)
cd web; npm run chat:index                                     # Ask: embed changed corpus entries
.venv\Scripts\python -m pytest pipeline/verify -q     # Phase 0+ gate, part 1
cd web; npm ci; npm run build           # Phase 4+ gate, part 2 (required once docs/PHASE.txt >= 4)
cd web; npm run preview                  # serve the built site at http://localhost:4173
```

## Git

- Commit only when asked.
- Commit messages: imperative subject, then a body explaining the why. Name the phase when a phase exit is reached.
- Never commit `data/raw/`, `.claude/state/`, or secrets.
