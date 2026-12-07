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

`data/processed/chat/corpus.jsonl` holds three kinds of entry. Every figure the bot shows comes from them. Policy passages do carry figures (for example dollar amounts); the model is told to cite policy figures as that document's figures. The checker does not tie a policy figure to a place.

- **Cards** (`card`): one per region and displayed measure, built from the published bundle in `web/public/data/`. They use the site's own formatting, so they match the map. Layers the site hides are left out. Estimates keep `≈`. N/A stays N/A.
- **Methods** (`method`): passages from the site guide (including "Reading the numbers"), the caveats of displayed layers, and `docs/STAGES.md`, `docs/GRANTS.md` and `docs/PRESERVATION.md`. Guide and caveat passages link to the site; the site does not serve `docs/`, so doc passages link to the file in the public repository (recorded in `docs/HANDOFF_KIMI_3D.md`).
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
- **Budget 2026.** Every fetched chapter, annex and section is in the corpus, in English and French (owner ruling 2026-12-06: nothing is excluded). There is no heading allowlist.

## Rebuild the corpus

No network is needed. `run_phase3` runs it. It also writes the checker's gazetteer of region and measure names, `web/worker/src/gazetteer.json`, from the same cards. To run it alone:

```powershell
.venv\Scripts\python -m pipeline.builders.chat_corpus
```

To fetch or refresh the policy documents (network):

```powershell
.venv\Scripts\python -m pipeline.sources.policy_docs
```

## Index the corpus

Only the owner does this, with their own Cloudflare login. It is never run in CI.

Run everything from `web/`, in this order. Steps 1–7 were done on 2026-12-06 in the owner's account, with the owner's authorisation and existing wrangler login: D1 `atlas-ask` (`8f1f818e-5d26-4967-a858-465aa390e958`), KV `atlas-ask` (`254fbfd5526149459d2e1f57b337793d`) and Vectorize `atlas-ask` (1,024 dimensions, cosine). The ids are now in both configs. Repeat only step 7 after the corpus changes.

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
4. Create the Vectorize index:
   ```powershell
   npx wrangler vectorize create atlas-ask --dimensions=1024 --metric=cosine
   ```
   1,024 is the documented output size of `@cf/baai/bge-m3`. Dimensions cannot change later. Starting the indexer before the index exists has not been verified, so create the index first.
5. Terminal 1: start the local indexer, bound to the loopback address:
   ```powershell
   npx wrangler dev -c worker/wrangler.indexer.jsonc --port 8788 --ip 127.0.0.1
   ```
   The indexer's own guard (`isLocal`) only checks the request's hostname (`127.0.0.1`, `localhost`, `[::1]`); `--ip 127.0.0.1` is what keeps other machines from reaching it.
6. Terminal 2: confirm the embedding dimensions. Every indexer route needs the header `X-Atlas-Indexer: 1`.
   ```powershell
   Invoke-RestMethod http://127.0.0.1:8788/dims -Headers @{ "X-Atlas-Indexer" = "1" }
   ```
   If it does not report 1024, stop terminal 1, delete the (still empty) index with `npx wrangler vectorize delete atlas-ask`, create it again with the reported value, and start terminal 1 again.
7. Terminal 2: embed the corpus.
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

**First live run 2026-12-06** ([qa/ask_eval_2026-12.md](../qa/ask_eval_2026-12.md)): Gemma 32/40 and GLM 33/40 matched expectation, all off-topic questions refused, one wrong figure per model (a Budget table row; the checker now rejects table-row numbers). `GEN_MODEL` (`@cf/google/gemma-4-26b-a4b-it`) and `MIN_SCORE` (`0.45`) remain the defaults until a re-run shows zero wrong figures and a person signs off.

## Privacy

What the code and configs show:

- The Worker has no `console` logging, and observability is disabled in both Wrangler configs. Questions and answers are not logged or stored.
- The client IP is used only as a one-way hash that keys the rate limiter. The hash is not stored.
- KV holds only the day's Neuron estimate, under the key `neurons:<UTC date>`. It expires after two days. See [Allowance](#allowance) for the counter's limits.
- D1 and Vectorize hold the corpus only.

Verified 2026-12-06: Cloudflare's [Workers AI data usage](https://developers.cloudflare.com/workers-ai/platform/data-usage/) page (last updated 2026-10-16) states zero data retention for standard inference requests and no training on customer content. This covers the Workers AI models used here. It does not cover AI Gateway or logging, which this Worker does not use.

## Allowance

Workers AI's free allowance is 10,000 Neurons a day (Cloudflare docs, read 2026-12-02; check again before release) and resets at 00:00 UTC. The Worker stops generating at an estimated 9,000 Neurons a day (`DAILY_CAP` in `web/worker/src/budget.ts`) and answers with sources only until the reset. Rate limit: 6 requests per 60 seconds per hashed IP.

### Limits of the budget counter

The day counter is a KV key, kept for this branch (spec §6). Accept these limits before release, or move the counter to D1:

- KV allows about one write per second to the same key. The Worker writes once per request (the embedding and generation estimates summed, after the request settles), so bursts above that rate lose updates.
- Workers Free has a daily KV write quota. Every request that reaches a model spends one write.
- KV reads are cached at the edge, so a fresh total can take time to be seen. The counter can run behind under load.
- A failing write is swallowed on purpose: it never changes the answer. The total then undercounts.
- Local `wrangler dev` runs use the same remote KV and spend the same writes and Neurons.

On Workers Free the real backstop is Workers AI itself: once the free allocation is used, its quota error is mapped to the `allowance` reason and the panel shows sources only. The counter only stops earlier, with a margin.

## Known limits

- The checker is lexical. Idiomatic wording for trends, superlatives or equality can slip through. The prompt, the live evaluation and the independent audit are the backstops.
- A card's unit label is not required in the answer: the live run had "5,6 (2021)" for a percentage card, without "%". Numbers found only in a policy table row are rejected (table cells lose their column headings and units).
- The checker reads a figure against the nearest place named before it, and region and measure names from the generated gazetteer. Known false passes, left open for the independent audit (found by the final re-review):
  - A figure with no place before it is not checked, so "Patents per 100k: 5.5 in Grand Falls-Windsor and 3.0 in St. John's" with the two places swapped passes.
  - A measure swap between two co-cited cards in one sentence passes, because measures are checked per sentence, not per figure.
  - A denominator added to a card that has none ("19 research chairs per 100k"), and a denominator word the checker does not know ("per 100,000 households"), pass.
  - A policy figure named with a place ("St. John's will receive $750 million") passes.
  - A vintage year beside a value passes even when it is not that value's year.
  - Nicknames for places are not recognised.
- A card figure must keep its denominator in its own sentence ("Montréal's was $63,925" after a sentence that said "GDP per person" is sent to sources only). This is a safe false fail.
- Answers are only as good as the retrieved entries. When retrieval finds nothing relevant, the panel says so.
- The panel shows only in builds made with `VITE_ASK=1`.

## Release gate

**Released 2026-12-07 (UTC) on the owner's decision, before every check passed.** The owner told Claude to deploy all
finished work and to switch Ask on once PR #2 (checker fixes) was merged. Main at `c2ad349` was deployed with
`VITE_ASK=1` and `ASK_ENABLED:true` (Worker version `6bf1217b-bfcc-4b78-9ad0-981836e4d33f`). The corpus and gazetteer
match the index loaded that day (912 new patent cards; 10,273 entries).

Checks still open at release:

- the independent audit;
- the account plan;
- the budget counter. The free 10,000 Neurons are per account, and on release day Workers AI refused calls while the
  Worker's own counter read 6,447. Users then get sources only, with "Answers resume at 00:00 UTC".

The live evaluation also has questions 23-40 of the third run still to do.

Before the release, the panel was to stay off the public site until every check below passed.

| Check | State |
| --- | --- |
| Owner's Cloudflare setup done (login, D1, KV, Vectorize, remote schema, index loaded) | Passes (2026-12-06; 8,588 vectors) |
| No `PASTE_` token remains in `web/worker/wrangler*.jsonc` | Passes (2026-12-06) |
| Zero data retention confirmed | Passes (2026-12-06, Workers AI data-usage page) |
| Live evaluation run, results in `qa/ask_eval_*`, wrong-figure count zero | Fails: run 2026-12-06, 1 wrong figure per model (table row; checker fixed since), re-run needed. See `qa/ask_eval_2026-12.md` |
| `GEN_MODEL` and `MIN_SCORE` chosen by the evaluation | Not done; defaults kept until a re-run has zero wrong figures |
| Independent audit recorded in `qa/VERIFICATION_REPORT.md` | Not run |
| Account plan confirmed (Workers Free or Paid) | Not done |
| Budget counter limits accepted, or counter moved to D1 (see [Limits of the budget counter](#limits-of-the-budget-counter)) | Not done |
| Corpus rebuilt against the bundle being deployed and `npm run chat:index` run (index matches that corpus) | Not done |
| Panel–Worker contract test passes (`web/src/ask.test.ts`, real corpus row shapes keep their sources) | Passes at this commit |
| `pytest pipeline/verify -q` and `cd web; npm run build` pass | Passes at this commit |

Check for leftover placeholders (no output means clean):

```powershell
Select-String -Path web\worker\wrangler*.jsonc -Pattern PASTE_
```

## Release (only after the gate passes and the owner says so)

Required first: rebuild the corpus against the bundle being deployed, then embed it, so the index and the checker's gazetteer match the published site. The index is not tied to the site build; a stale index answers from old figures.

```powershell
.venv\Scripts\python -m pipeline.builders.chat_corpus
cd web; npm run chat:index; cd ..
```

Then:

```powershell
cd web; $env:VITE_ASK="1"; npm run build:workers; Remove-Item Env:VITE_ASK
npx wrangler deploy -c worker/wrangler.jsonc --var ASK_ENABLED:true
```

This replaces the assets-only deploy (`cf deploy ./dist`) for the same Worker name. The Godot session's deploy command must switch to it at the same time. Do not run these commands before the gate passes.
