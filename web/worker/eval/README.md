# Ask the atlas: evaluation

`questions.json` holds 40 questions (20 English, 20 French, none containing a figure other than a year or the "per 100,000" unit).
`run.ts` sends them to a local Worker and records, for each, what came back and the best retrieval score (`debug.best`).
`debug.best` is a similarity score, not a statistic. It is returned only when the Worker runs with `EVAL=true`, and the site never shows it.

The offline parts are done and tested: the debug flag, the question set (every question passes `validateRequest`, region ids `001` St. John's and `462` Montréal match `regions.json`) and the runner.
The live runs below need the owner's Cloudflare resources (Workers AI, Vectorize, D1, KV) and have not been run. No results exist yet.
Do not write `qa/ask_eval_*` by hand; they are produced by these steps.

`tsx` is already a dev dependency, so `npx tsx` works from `web/`.

## Before you start

Done by the owner, in their own Cloudflare account (Task 8):

- `npx wrangler login`.
- Create the D1 database `atlas-ask`, a KV namespace and the Vectorize index `atlas-ask`.
- Apply the remote schema: `npx wrangler d1 execute atlas-ask -c worker/wrangler.jsonc --remote --file=worker/schema.sql`.
- Measure the embedding dimensions with the indexer's `/dims` route (Vectorize needs them at creation), then load the index with `npm run chat:index`. The indexer answers only requests that carry its header:
  `Invoke-RestMethod http://127.0.0.1:8788/dims -Headers @{ "X-Atlas-Indexer" = "1" }`
- Replace `PASTE_D1_ID` in both `worker/wrangler.jsonc` and `worker/wrangler.indexer.jsonc`, and `PASTE_KV_ID` in `worker/wrangler.jsonc`, with the real ids.
  Until this is done, `wrangler dev` with remote bindings fails.

## Spend

The KV binding in `worker/wrangler.jsonc` is remote (`"remote": true`), so a local `wrangler dev` run reads and writes the real day counter. Evaluation and preview spend count against the real allowance.

The Worker stops generating at 9,000 estimated Neurons per day (`DAILY_CAP` in `src/budget.ts`). The free allowance is 10,000 and resets at 00:00 UTC.
Two runs of about 1,300 Neurons each fit in one day if earlier use leaves room.
A `got` of `allowance` means the run hit the cap; repeat that run the next UTC day.

Read the day's spend from KV. The key is `neurons:<UTC date>`:

```powershell
cd web
npx wrangler kv key get --binding KV --remote -c worker/wrangler.jsonc neurons:2026-12-04   # replace with today's UTC date; empty means 0
```

## Procedure

1. Check the day's Neuron spend first. Each model run is about 8 minutes and about 1,300 Neurons; split across days if needed.
2. Run the first candidate. `MIN_SCORE:0` turns the relevance gate off, so every question reaches the model and records its best score.
   Terminal 1 runs the dev server, terminal 2 runs the questions. Stop the dev server (Ctrl+C) when the run ends.

   ```powershell
   cd web
   npx wrangler dev -c worker/wrangler.jsonc --port 8787 --var ASK_ENABLED:true --var EVAL:true --var GEN_MODEL:@cf/google/gemma-4-26b-a4b-it --var MIN_SCORE:0
   # terminal 2, from web/:
   npx tsx worker/eval/run.ts gemma-4-26b-a4b-it
   ```

   Set `ASK=http://host:port` if the Worker is not on `http://127.0.0.1:8787`. A non-JSON reply or a 429 is recorded as `http_<status>`, a failed connection as `network_error`, and the run continues. The results file is rewritten after every question, so a stopped run keeps its partial results.
3. Repeat with `--var GEN_MODEL:@cf/zai-org/glm-4.7-flash` and `npx tsx worker/eval/run.ts glm-4.7-flash`.
   Output goes to `qa/ask_eval_<model>.json`.
4. Choose the threshold. From the `best` scores, set `MIN_SCORE` to the midpoint between the highest score among `no_match` questions and the lowest among in-scope `answer` questions.
   If the ranges overlap, choose the value that rejects every off-topic question and record how many in-scope questions it turns into sources-only.
5. Read every answer and write `qa/ask_eval_2026-12.md`. For each model record:
   - questions that matched expectation (`expect: "sources"` accepts any sources-only reason; `no_match` needs that exact reason);
   - answers shown versus sources-only;
   - checker failure rate (`unchecked` divided by attempts);
   - French quality notes;
   - Neurons per answer (KV day total divided by answers);
   - a "wrong figure" column.
6. Reading rule: a person compares every figure in every shown answer, one by one, with the source it cites. The count of wrong figures must be zero. A model with any wrong figure is not chosen, whatever its other scores.
7. Choose the model with zero wrong figures, then better French, then fewer Neurons per answer. Set `GEN_MODEL` and `MIN_SCORE` in `worker/wrangler.jsonc`, and commit the results with the change.
