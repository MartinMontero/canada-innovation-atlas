# Ask the atlas

Status: built on branch `ask-the-atlas`. It is **not released**. Public release is blocked until every item in the [Release gate](#release-gate) table passes. The open items include the owner's Cloudflare setup, the live evaluation and the independent audit.

Design: [docs/superpowers/specs/2026-12-03-ask-the-atlas-design.md](superpowers/specs/2026-12-03-ask-the-atlas-design.md). Authority: the second owner-approved exception in `CLAUDE.md`.

## What it can and cannot do

It can:

- Take a question in English or French, up to 500 characters.
- Use the region and lens the visitor has selected, so "here" questions work.
- Give a short answer. Every sentence cites a source (an atlas data card, an atlas method note, or an approved policy document), except one short opening sentence (12 words or fewer). The model is told to use at most four sentences; the checker does not count them.
- Show the matching sources instead, when it has nothing relevant or cannot check an answer.

It cannot:

- Answer from outside the corpus. It has no web access and no memory between questions or visits.
- Describe trends, rank places, or compare places unless a cited entry says so.
- Give a number that is not in a cited entry. A checker tests every answer before it is shown. If the check fails, the panel shows sources only.

Sources-only reasons: `no_match` (nothing relevant), `unchecked` (the check failed), `allowance` (the daily budget is used), `busy`, `error`, and `rate_limited` (HTTP 429, no sources).

The panel appears only when the site is built with `VITE_ASK=1`. The endpoint `/api/ask` returns 404 unless the Worker variable `ASK_ENABLED` is `"true"`.

## Corpus

`data/processed/chat/corpus.jsonl` holds three kinds of entry. Every figure the bot shows comes from them. The documents themselves contain no statistics of their own, and policy figures are cited as that document's figures, never merged with atlas data.

- **Cards** (`card`): one per region and displayed measure, built from the published bundle in `web/public/data/`. They use the site's own formatting, so they match the map. Layers the site hides are left out. Estimates keep `≈`. N/A stays N/A.
- **Methods** (`method`): passages from the site guide (including "Reading the numbers"), the caveats of displayed layers, and `docs/STAGES.md`, `docs/GRANTS.md` and `docs/PRESERVATION.md`.
- **Policy** (`policy`): passages from the owner-approved list below. Each keeps its title, date, URL and licence.

### Policy documents

Fetched by `pipeline/sources/policy_docs.py` into `data/raw/policy/`. Licences are as recorded in the passages.

| Document | Source | Licence as recorded |
| --- | --- | --- |
| Budget 2026 (selected sections) | Finance Canada, budget.canada.ca | Government of Canada terms and conditions (non-commercial reproduction with attribution) |
| Strategic Innovation Fund | ISED (fallback, see below) | Government of Canada terms and conditions (non-commercial reproduction with attribution) |
| Global Innovation Clusters | ISED | Government of Canada terms and conditions (non-commercial reproduction with attribution) |
| Canada Research Chairs | Tri-agency Institutional Programs Secretariat | Government of Canada terms and conditions (non-commercial reproduction with attribution) |
| Canada Excellence Research Chairs | Tri-agency Institutional Programs Secretariat | Government of Canada terms and conditions (non-commercial reproduction with attribution) |
| IRAP (NRC grants and contributions record) | open.canada.ca | Open Government Licence - Canada |
| NSERC, SSHRC and CIHR award data descriptions | open.canada.ca | Open Government Licence - Canada |
| Proactive-disclosure grants record (`pd_grants`) | open.canada.ca | Open Government Licence - Canada |
| CIPO patent data dictionary description | open.canada.ca | Open Government Licence - Canada |
| Table metadata for each StatCan table the atlas uses | Statistics Canada WDS | Statistics Canada Open Licence |

What fell back or was excluded (details in `data/ISSUES.md`):

- **IRAP.** The NRC page answers every automated request with HTTP 403. It was not bypassed. The IRAP description comes from the NRC Grants and Contributions record on open.canada.ca (OGL-Canada).
- **SIF.** The approved English URL redirects to the page now titled Strategic Response Fund. The approved French URL returned 404, so the French page is the `hreflang` alternate that the English page advertises.
- **Budget 2026.** Only sections on an explicit allowlist of headings are kept (innovation and commercialisation, helping innovators scale, rewarding innovation, and the SR&ED tax incentive). Anything else is excluded when unsure. This leaves out, for example, the AI section and the entrepreneurs section ("Backing Canada's next generation of entrepreneurs"). The allowlist is `BUDGET_ALLOW` in `pipeline/builders/policy_passages.py`.

## Rebuild the corpus

No network is needed. `run_phase3` runs it. To run it alone:

```powershell
.venv\Scripts\python -m pipeline.builders.chat_corpus
```

To fetch or refresh the policy documents (network):

```powershell
.venv\Scripts\python -m pipeline.sources.policy_docs
```

## Index the corpus

Only the owner does this, with their own Cloudflare login. It is never run in CI.

Run everything from `web/`, in this order. All Cloudflare steps are the owner's, in their own account, and none is done yet. Both configs still contain the `PASTE_` tokens.

1. `npx wrangler login`.
2. Create the resources:
   ```powershell
   npx wrangler d1 create atlas-ask
   npx wrangler kv namespace create atlas-ask
   ```
3. Replace `PASTE_D1_ID` in both `worker/wrangler.jsonc` and `worker/wrangler.indexer.jsonc`, and `PASTE_KV_ID` in `worker/wrangler.jsonc`, with the real ids.
   Then apply the schema:
   ```powershell
   npx wrangler d1 execute atlas-ask -c worker/wrangler.jsonc --remote --file=worker/schema.sql
   ```
4. Terminal 1: start the local indexer (it answers localhost only):
   ```powershell
   npx wrangler dev -c worker/wrangler.indexer.jsonc --port 8788
   ```
5. Terminal 2: measure the embedding dimensions. Every indexer route needs the header `X-Atlas-Indexer: 1`.
   ```powershell
   Invoke-RestMethod http://127.0.0.1:8788/dims -Headers @{ "X-Atlas-Indexer" = "1" }
   ```
6. Create the Vectorize index with the measured value. Dimensions cannot change later.
   ```powershell
   npx wrangler vectorize create atlas-ask --dimensions=<measured value> --metric=cosine
   ```
7. Stop terminal 1 and start it again, so the Vectorize binding connects.
8. Terminal 2: embed the corpus.
   ```powershell
   npm run chat:index
   ```

The first load embeds every entry. Keep it under the day's allowance (check the day's spend first; see the evaluation README).

The loader compares hashes, so it embeds only new or changed entries and deletes removed ones.

## Local preview

From `web/`, with the index loaded and real ids in the configs:

```powershell
npx wrangler dev -c worker/wrangler.jsonc --port 8787 --var ASK_ENABLED:true
```

Build the site with `VITE_ASK=1` so the panel appears. All bindings are remote, including KV, so preview and evaluation runs use Workers AI and count against the real day counter and the free allowance.

## Evaluation

`web/worker/eval/` holds 40 questions (20 English, 20 French) and a runner. The procedure, spend rules and reading rule are in [web/worker/eval/README.md](../web/worker/eval/README.md). In short: run each candidate model, record best retrieval scores, choose `MIN_SCORE`, then read every answer and compare each figure with its cited source. A model with any wrong figure is not chosen.

**Not run yet.** `GEN_MODEL` (`@cf/google/gemma-4-26b-a4b-it`) and `MIN_SCORE` (`0.45`) in `web/worker/wrangler.jsonc` are the plan's defaults. Evaluation has not chosen them. No `qa/ask_eval_*` files exist.

## Privacy

What the code and configs show:

- The Worker has no `console` logging, and observability is disabled in both Wrangler configs. Questions and answers are not logged or stored.
- The client IP is used only as a one-way hash that keys the rate limiter. The hash is not stored.
- KV holds only the day's Neuron estimate, under the key `neurons:<UTC date>`. It expires after two days.
- D1 and Vectorize hold the corpus only.

Requirement, not yet verified: the owner must confirm on the Workers AI model pages that each model in use (`@cf/baai/bge-m3`, and the chosen generation model) shows zero data retention. A model that does not show it must not be used. Do this before release.

## Allowance

Workers AI's free allowance is 10,000 Neurons a day (Cloudflare docs, read 2026-12-02; check again before release) and resets at 00:00 UTC. The Worker stops generating at an estimated 9,000 Neurons a day (`DAILY_CAP` in `web/worker/src/budget.ts`) and answers with sources only until the reset. Rate limit: 6 requests per 60 seconds per hashed IP.

## Known limits

- The checker is lexical. Idiomatic wording for trends, superlatives or equality can slip through. The prompt, the live evaluation and the independent audit are the backstops.
- Answers are only as good as the retrieved entries. When retrieval finds nothing relevant, the panel says so.
- The panel shows only in builds made with `VITE_ASK=1`.

## Release gate

The panel stays off the public site until every check below passes.

| Check | State |
| --- | --- |
| Owner's Cloudflare setup done (login, D1, KV, Vectorize, remote schema, index loaded) | Not done |
| No `PASTE_` token remains in `web/worker/wrangler*.jsonc` | Fails: tokens remain |
| Zero data retention confirmed on the model pages | Not checked |
| Live evaluation run, results in `qa/ask_eval_*`, wrong-figure count zero | Not run; count unknown |
| `GEN_MODEL` and `MIN_SCORE` chosen by the evaluation | Not done; plan defaults in use |
| Independent audit recorded in `qa/VERIFICATION_REPORT.md` | Not run |
| `pytest pipeline/verify -q` and `cd web; npm run build` pass | Passes at this commit |

Check for leftover placeholders (no output means clean):

```powershell
Select-String -Path web\worker\wrangler*.jsonc -Pattern PASTE_
```

## Release (only after the gate passes and the owner says so)

```powershell
cd web; $env:VITE_ASK="1"; npm run build:workers; Remove-Item Env:VITE_ASK
npx wrangler deploy -c worker/wrangler.jsonc --var ASK_ENABLED:true
```

This replaces the assets-only deploy (`cf deploy ./dist`) for the same Worker name. The Godot session's deploy command must switch to it at the same time. Do not run these commands before the gate passes.
