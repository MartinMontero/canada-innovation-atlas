# Missing work and unreachable sources

The complete open list for the Atlas of Canadian Innovation, as of 2026-12-07 (UTC). Every item says who acts, the exact
next step, and how to tell it is done. Sources and pages that could not be reached are in part B, with direct links.
Background detail for sources stays in [FOLLOW_UP_SOURCES.md](FOLLOW_UP_SOURCES.md) and [data/ISSUES.md](../data/ISSUES.md).
This file is the one to-do list; the hand-off prompt for other models is [HANDOFF.md](HANDOFF.md).

Live site: https://atlas-canadian-innovation.these3remain.workers.dev (Worker version
`806992c1-48b5-4c55-94f4-0bcb129f93ae`, main `91076ff`, deployed 2026-12-07 ~09:45 UTC, **Ask switched off**; see A2
item 0). The five F10 layers display under independent verdicts §19 and §20.

Who acts: **Owner** = a person must do it (sign-in, e-mail, decision). **Engineer** = any coding agent or developer
can do it from this repository. **Retry** = no person needed, try again later.

---

## A. Missing work

### A1. Urgent: four layers are live that their own audit says must not display (Engineer + Owner)

Commit e5b6a4e switched on `patents_ip`, `federal_reach`, `tech_funding` and `innovation_chain` when F10 coverage
reached 99%. An independent audit of those four layers was run on 2026-12-03 (scripts `qa/audit/d01_*` to `d10_*`).
Its verdict: **F10 is correct; none of the four layers may display until its listed items are fixed.** They display
on the live site today (`web/public/data/layers.json`: `display: true`).

**Progress (branch `fix-f10-layers`, 2026-12-07):** the owner chose to keep the layers up while they are fixed.
The audit is committed as §17 of `qa/VERIFICATION_REPORT.md`; independent re-audits followed in §18 (round 2,
findings R1–R9) and §19 (round 3, findings S1–S6). §19 clears `patents_ip`, `innovation_chain` and `intl_patents`,
which now carry an `"audit"` key and display. `federal_reach` and `tech_funding` waited only on S2 (the placement
caveat), fixed on this branch together with S1 (Umicore placed at Loyalist) and S6 (exact verdict-line test); the
scoped independent check in §20 confirmed them, so both carry a §20 audit key and display. All five layers are now
cleared. Still open, none blocking: the audit-key test does not notice a later section withdrawing a verdict (§20), S3 (one agreement is 96–99.8%
of every top-5 reach region; noted per value, not marked on the map), S4 (K2X, L3J unplaced: Stittsville and
Beamsville are not census subdivisions; no figure changes), S5 = R9/m4 (no minimum base for small-region rates:
Sept-Îles 0.01, the North ER 0.0), R6 partly fixed, and the minor items listed in §19. `ai_talent` turns itself on
outside the gate (`emit.ai_talent_layer`) and has never had an independent audit.

Before that branch: **the audit was not committed.** It existed only in the main checkout's working tree
(`C:\Users\User\dev\canada-innovation-atlas`): `qa/VERIFICATION_REPORT.md` (uncommitted §16, 198 lines) and the
untracked `qa/audit/d01_*` to `d10_*` scripts and outputs. That checkout also has uncommitted edits to
`.claude/launch.json` and `CLAUDE.md`, and the untracked `docs/superpowers/` (the Ask design spec and plan).

| Step | Who | Action | Done when |
|---|---|---|---|
| 1 | Owner | Decide: hide the four layers now (rebuild with their `display` false and redeploy), or keep them up while they are fixed. | Decision recorded in `docs/CHAT.md` style in `qa/VERIFICATION_REPORT.md` |
| 2 | Engineer | Commit the audit. Branch from main, copy in the main checkout's `qa/audit/d0*` and `d10*` files and its §16 of `qa/VERIFICATION_REPORT.md`. **Renumber it**: main already has a §16 ("Ask the atlas: release gate"), so the audit becomes §17. Do not commit `.claude/launch.json` (local preview config). | Audit on main |
| 3 | Engineer | Fix the items below, rebuild (`run_phase3`), rerun the matching `d*` script, and record a re-audit verdict per layer. | Each layer's verdict reads "may display" |

Findings to fix (full text, file and line references are in the audit):

| Id | Layer(s) | Problem | Fix |
|---|---|---|---|
| **C1 (critical)** | federal_reach | The regex `Strategic Innovation Fund` matches no programme name. Proactive Disclosure says "SIF Stream 1- R&D" or "FIS Volet…". 66 agreements ($6,968.6M) are missing, about 3× what the layer counts, yet every label says SIF is included. Adding SIF moves 13 of 41 CMAs by 5+ ranks. | `pipeline/builders/federal_funding.py:45`: match `^SIF\b\|Strategic Innovation Fund\|\bFIS\b`. Add a test that SIF dollars are non-zero. Or remove SIF from every label (`emit.py`, `i18n.ts`, `Shell.tsx:104`). |
| M1 | all four | Postal areas with no residents have no F10 weight, so their inventors and dollars are dropped: M5K (410 patent fractions), H4T ($174.8M). | Fallback in `fsa_weights.py:181-186`: a zero-population FSA takes its polygon's CMA/ER by area, plus a recorded crosswalk for M5K, M5X, M5L, H4Z, V7X, V7Y. Report what was placed this way. |
| M2 | patents_ip (also intl_patents wording) | 8.94% of inventor fractions are not located, unevenly by province, and this is not disclosed. 14.1% sit at shared workplace postal codes, so "by inventor home" is wrong. | Caveat with the located share (91%) and the reasons. Say "inventor address (home or workplace)" in EN and FR, including the `intl_patents` caveat. |
| M3 | patents_ip, innovation_chain | "Domestic IP retention" measures who filed: only 1.9% passed to foreign owners after filing. The leakage alarm (< 40) cannot fire (range 79.9–100). | Rename it "Canadian-owned share of CIPO applications". Show "transferred abroad after filing" separately. State the CIPO-only limit. Recalibrate the alarm or show "cannot be assessed". Fix `guide.ts:23,113`. |
| M4 | patents_ip | The label "Patents per 100k" shows an annual mean of fractional applications. | "Patent applications per 100k per year (2017–21 mean)", EN and FR (`i18n.ts:151`, `Shell.tsx:103`). |
| M5 | federal_reach, tech_funding | Intermediaries and head offices decide the leaders. One Ocean Supercluster agreement is 73% of Charlottetown's #1 figure. CIFAR is placed in Toronto, SCALE AI in Montréal. IBM's $210M is placed at its Markham head office, not the Bromont plant. | Flag or exclude pass-through intermediaries. Mark a region where one agreement is more than 50% of its total. Disclose head-office placement (EN, FR). |
| M6 | federal_reach, tech_funding | The same fact shows as 0 in 57 CMA/CAs and 10 ERs and as N/A elsewhere (`federal_funding.py:71`). | One rule for both lenses ("0 disclosed agreements" if stated, or N/A everywhere). |
| M7 | innovation_chain | The Scale-up stage counts schools, hospitals and government (NAICS 61/62/91). That changes 7 of 41 diagnoses. | Exclude 61/62/91 in `stage_inputs.py:160-169` and add a test, or disclose the 7 dependent labels. |
| M8 | innovation_chain, federal_reach | Field Guide text contradicts live data (`web/src/guide.ts:87,94,95,101,144`), EN and FR. | Rewrite from `docs/STAGES.md`. Make the `CHAIN.status` sentence conditional. |
| M9 | all four | `f10_closed()` alone turns the layers on; SPEC §5.8 requires "closed AND verified". | Give each layer an `"audit"` condition, like `science`, that must name a passing verdict before `display` is true (`emit.py:37-43,346-350`). |
| m1–m12 | various | Minor items: SPEC §5.7 wording, coastal ER gaps, undisclosed gaps, no minimum base for per-100k, duplicate inventor names, false positives in AI/IA tags, the $25k floor, amendment ordering, unreachable Track 2, caveats shown in English in French mode (`Shell.tsx:279`), and the CA "Not computable" colouring. Also edge-FSA splitting. | See the audit; none blocks on its own. |

### A2. Ask the atlas: release checks still open (Owner + Engineer)

Ask was released on 2026-12-07 on the owner's decision, before these checks passed ([CHAT.md](CHAT.md#release-gate)).

| # | Who | Item | Exact next step | Done when |
|---|---|---|---|---|
| 0 | Engineer | **Ask is off until its index matches main `91076ff`.** On 2026-12-07 `npm run chat:index` found 5,223 changed entries (≈619 neurons) and failed on the first batch: `AiError: 4006: you have used up your daily free allocation of 10,000 neurons`. D1 still holds the pre-#4 corpus, so Ask would quote old figures (federal reach without SIF, for one) that contradict the map. The site was deployed with `ASK_ENABLED:false` (`/api/ask` answers 404 by design, `web/worker/src/index.ts:50`). | After 00:00 UTC: detached worktree at `origin/main`, `npm ci`, start the indexer (`npx wrangler dev -c worker/wrangler.indexer.jsonc --port 8788 --ip 127.0.0.1`), `npm run chat:index` until it reports 0 changed, then the usual deploy with `--var ASK_ENABLED:true`. Do this before item 1, which spends the same allowance. | `chat:index` reports `changed 0`; live `/api/ask` answers |
| 1 | Engineer | **Evaluation questions 23–40** of the third run (stopped when the account's Workers AI allowance ran out). | After 00:00 UTC, with no other Ask traffic planned that day: follow `web/worker/eval/README.md` ("Live runs"). Run both models. Save results as `qa/ask_eval_<model>.json` and add a section to `qa/ask_eval_2026-12.md`. The run spends the same daily allowance as the public site. | 40/40 answered, wrong-figure count recorded |
| 2 | Owner | **Read every figure** in every shown answer against its card (README step 6). | Open `qa/ask_eval_2026-12.md` and the JSON files; tick each figure. | Owner's sign-off line in `qa/ask_eval_2026-12.md` |
| 3 | Owner | **Confirm `GEN_MODEL` and `MIN_SCORE`.** Gemma `@cf/google/gemma-4-26b-a4b-it` and 0.45 are configured. | Choose from the evaluation; change `web/worker/wrangler.jsonc` vars if needed and redeploy. | CHAT.md gate row passes |
| 4 | Engineer, not Claude | **Independent audit of the Ask checker.** It is not run. It must be a fresh reviewer who did not write the checker. | Scope in `qa/VERIFICATION_REPORT.md` §16.1. Known false-pass classes are in [CHAT.md "Known limits"](CHAT.md#known-limits): a figure with no place before it, a measure swap within one sentence, an invented denominator, a policy figure with a place, a wrong vintage year, nicknames. Write adversarial cases into `web/worker/src/check.test.ts`, then fix or document each class. | Verdict recorded in `qa/VERIFICATION_REPORT.md` |
| 5 | Owner | **Account plan check: Workers Free or Paid.** | Open https://dash.cloudflare.com/ → Workers & Pages → Plans, and check which plan the account is on. Compare with https://developers.cloudflare.com/workers-ai/platform/pricing/ and https://developers.cloudflare.com/kv/platform/limits/. Record the plan in CHAT.md. | Gate row "Account plan confirmed" passes |
| 6 | Owner decides, Engineer builds | **Budget counter limits.** The free 10,000 Neurons/day are per account. On release day Workers AI refused calls while the Worker's KV counter read 6,447, because other usage on the account (local runs, evaluation) is not counted. KV also loses writes in bursts and is eventually consistent. | Choose one: (a) accept the limits as documented in CHAT.md "Limits of the budget counter"; (b) move the counter to D1 (atomic `UPDATE … SET n = n + ?`); (c) on Paid, raise `DAILY_CAP` in `web/worker/src/budget.ts` to a chosen spend. | Gate row passes |
| 7 | Engineer | **Corpus/index match check** gate row says "Not done". It was done on release day (10,273 entries, 912 patent cards). | Mark the CHAT.md row as passing, with the date. Re-run `chat_corpus` + `npm run chat:index` after every data rebuild that changes the bundle. | Row updated |

### A3. Ask the atlas: engineering follow-ups found in live testing (Engineer)

| Item | Where | What to do |
|---|---|---|
| **The "strengthen" trend rule gives false positives.** Wording like "to strengthen innovation" (a policy aim) is read as a trend claim. | `web/worker/src/claims.ts` trend rule | Owner decides whether to narrow it. A false fail (sources only) is safe; narrowing risks false passes. Add test cases either way. |
| **Retrieval gap.** "Why is High River…" type explanation questions get `no_match`: no card explains *why*. | retrieval / corpus | Expected behaviour (the atlas has no causal text). Optionally add method cards that explain each measure, then re-index. |
| **Duplicate source id** in the sources list of one answer. | `web/worker/src/ask.ts` `sourcesOnly` / fallback concat (`[...regionCards, ...fallback]` is not de-duplicated) | De-duplicate by `id` as `context` already does. Add a test in `ask.test.ts`. |
| **The budget counter does not see account-wide spend** (see A2.6). | `web/worker/src/budget.ts` | As A2.6. |
| **Godot session's deploy command.** The `cf deploy ./dist` assets-only deploy would replace the Worker and remove Ask. | other session's scripts | Every deploy must use `npm run build:workers` with `VITE_ASK=1`, then `npx wrangler deploy -c worker/wrangler.jsonc --var ASK_ENABLED:true` (see HANDOFF.md). |
| **`npm run deploy:workers` is the same trap, inside this repo.** It runs `cf deploy ./dist` and builds without `VITE_ASK=1`. | `web/package.json` | Replace it with a script that builds with `VITE_ASK=1` and runs the wrangler deploy above. Use a small Node wrapper so the env var works on Windows and POSIX. Until then, never run it. |

### A4. Source and data work (Owner unless noted)

| # | Who | Item | Next step | Link |
|---|---|---|---|---|
| 1 | Owner | **USPTO API key** (PatentsView bulk files). Optional: adds US grants with Canadian inventors. | Create a USPTO.gov account with MFA, fill the four Open Data Portal profile fields, then create the key under Manage API Key. Keep it in a password manager. Tell the engineer, who adds a worker that reads `USPTO_API_KEY` from the environment. | https://account.uspto.gov/profile/create-account · https://data.uspto.gov/apikey |
| 2 | Owner | **StatCan custom table** (regional business dynamics). Without it the Innovation Chain's startup/scale-up stages stay proxies. | Edit and send [STATCAN_CUSTOM_REQUEST.md](STATCAN_CUSTOM_REQUEST.md); ask for a quote first. | https://www.statcan.gc.ca/en/reference/refcentre/form · infostats@statcan.gc.ca |
| 3 | Owner | **CAIN permission** (accelerators and incubators). The terms forbid scraping. | Edit and send [CAIN_PERMISSION_REQUEST.md](CAIN_PERMISSION_REQUEST.md). Save the written reply outside the repo. | hello@cainetwork.ca · https://cainetwork.ca/terms |
| 4 | Owner | **Rulings on the research framework**, sections 13 (roadmap) and 15 (decisions), in `Canada Innovation Atlas Research.zip`. | Read both sections and write a ruling for each decision. No builder changes until then. | local file |
| 5 | Owner, optional | **City for Amii** in the institution list, so Amii's AI chairs count as a place. | Name the city (Edmonton); the engineer adds it with its source. | https://www.amii.ca/ |
| 6 | Owner, optional | **Clean US region list.** The browser copy of `REGPAT_REGIONS_US.TXT` is double-encoded. The Canadian layers do not use it. | In the OECD file-list PDF, right-click the link and choose "Save link as…". Then run `python -m pipeline.sources.oecd_files <file> --replace`. | https://webfs-sti.oecd.org/files/STI-PIE/IP_DATA/2026_2/OECD_REGPAT_202608/ |
| 7 | Engineer | **Bowmark roster exports not registered**: `canada_research_chairs.csv` (2,003 rows), `canada_excellence_research_chairs.csv` (34), `cifar_ai_chairs.csv` (148), in `scoutmontero-atlas-data.zip`. | Register them as cross-checks only (manifest entry, sha256, `is_estimated` false, licence noted). Write a test comparing them with the tri-agency payment counts and the saved CIFAR pages. Do not swap them in as the source. | local file |
| 8 | Owner (deferred) | **City-level venture capital.** No open CMA-level source; VC stays provincial (CVCA). | The owner is contacting VCs directly. | — |
| 9 | Engineer | **ISSUES.md row "Phase 2 open MAJORs … F10, F5 open"** is stale for F10 (the audit confirms F10). F5 still has no closing record. | Find F5 in `qa/VERIFICATION_REPORT.md` §10–§15. Record whether it is closed, then update the row. | [data/ISSUES.md](../data/ISSUES.md) |
| 10 | Engineer | **FOLLOW_UP_SOURCES row 16 is stale.** All 12 golden benchmarks are `"verified": true` now. | Mark the row resolved, with the date. | [FOLLOW_UP_SOURCES.md](FOLLOW_UP_SOURCES.md) |
| 11 | Engineer | Science layer **minor items m1, m3, m4** (§15.2) are still open. | See `qa/VERIFICATION_REPORT.md` §15.2. | — |

### A5. Repository housekeeping

| Who | Item |
|---|---|
| Owner | Merge PR #3 (this list, the hand-off and the release record): https://github.com/MartinMontero/canada-innovation-atlas/pull/3 |
| Owner | wecanjustbuildthings.dev PR #86 passes CI after the `@types/js-yaml` fix (3416cad) but is not merged: https://github.com/MartinMontero/wecanjustbuildthings.dev/pull/86 |
| Engineer | The main checkout's uncommitted `docs/superpowers/` (Ask spec and plan) and its `CLAUDE.md` edit. Commit them with the audit (A1 step 2), or discard them after checking they match the copies on main. |

---

## B. Sources and pages that could not be reached

The **State** column says whether each source is still blocked. Nothing blocked was ever replaced with substitute numbers.

| Source | Direct link | What came back | State | What unblocks it |
|---|---|---|---|---|
| Strategic Innovation Fund, French | https://ised-isde.canada.ca/site/fonds-strategique-innovation/fr | HTTP 503 "urgent maintenance" (2026-12-06, script and browser). The old URL https://ised-isde.canada.ca/site/strategic-innovation-fund/fr returns 404. | **Blocked** | Retry. The corpus uses the SRF French page meanwhile: https://ised-isde.canada.ca/site/isde/fr/programmes-initiatives/fonds-reponse-strategique |
| USPTO Open Data Portal / PatentsView | https://data.uspto.gov/ (old S3 bulk location: 403) | Sign-in notice only, on every page since 2026-06-18 | **Blocked: needs owner account** | A4.1 |
| StatCan custom tables, old link | https://www.statcan.gc.ca/en/services/custom | HTTP 503 (2026-12-06) | **Blocked**, but the working page is https://www.statcan.gc.ca/en/customized-products-services/statistical-information-services | A4.2 |
| CAIN directory | https://cainetwork.ca/directory | Not read: Terms of Service §3 and §5 forbid automated extraction and republishing without written permission | **Blocked: needs permission** | A4.3 |
| OECD REGPAT/HAN/Quality/Citations archives (`.7z`) and `REGPAT_REGIONS_US.TXT` | https://webfs-sti.oecd.org/files/STI-PIE/IP_DATA/2026_2/ | HTTP 403 to scripts | Resolved: the owner downloaded them in a browser; all 40 registered | Optional clean US list, A4.6 |
| NRC IRAP pages, EN and FR | https://nrc.canada.ca/en/support-technology-innovation/about-nrc-industrial-research-assistance-program · https://nrc.canada.ca/fr/soutien-linnovation-technologique/propos-programme-daide-recherche-industrielle-cnrc | HTTP 403 plus a Cloudflare human check | Resolved: the owner passed the check in the app browser and the page was saved | Re-save by hand if the pages change |
| Canada CIFAR AI Chairs roster | https://cifar.ca/ai/canada-cifar-ai-chairs/ (and `?fwp_paged=2`) | HTTP 403 to scripts | Resolved: saved from the app browser, 148 chairs | Re-save by hand to refresh |
| StatCan ArcGIS dissemination-block layer | (StatCan ArcGIS REST) | HTTP 504 on every request, 2026-11-30 to 12-02 | Resolved: replaced by the official 92-151-X and 92-163-X files | — |
| StatCan WDS `getCubeMetadata` 33-10-1176-01 | https://www150.statcan.gc.ca/t1/wds/rest/getCubeMetadata | HTTP 502 once (2026-11-30) | Resolved: HTTP 200 on retry | — |
| CIPO patent host | https://opic-cipo.ca (open.canada.ca `fe1dfbb9…`) | TLS chain missing an intermediate certificate | Resolved: verify against the OS trust store (`truststore`); verification stays on | — |
| OpenAlex API | https://api.openalex.org | HTTP 401 without a key | Resolved: the key is in the untracked `.env` | — |
| Owner's planning Google Doc | https://docs.google.com/document/d/1MyR0fYidaXRnD_JoqjvJcKesxj7R5hvO_tCGXzAFHQI | The research session could not fetch it | Resolved: read through the Drive connector | Recheck `CUSTOM_SPEC.md` if the doc changes |
| Strategic Innovation Fund, English | https://ised-isde.canada.ca/site/strategic-innovation-fund/en | 301 to the Strategic Response Fund | Resolved: the SRF FAQ says SRF replaces SIF | — |

### Data that does not exist at the needed geography (not access failures)

- **Venture capital by city:** provincial only (CVCA). Deferred by the owner.
- **BIGS beneficiaries and high-growth enterprises:** Canada only (33-10-0219/0221-01, 33-10-0143-01, which ends in 2013).
- **AI compute sites:** BC only (BC AI Ecosystem Compass). Federal Sovereign AI Compute awards appear only in news releases.
- **Startups and Scale-up by economic region:** not published, so all 76 ERs are "not computable" on the chain.
