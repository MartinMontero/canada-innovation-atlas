# Ask the atlas: live evaluation, 2026-12-06

Procedure: `web/worker/eval/README.md`. Local `wrangler dev` with remote Workers AI, Vectorize (8,588 vectors), D1 and KV,
`MIN_SCORE:0` (relevance gate off), `EVAL:true`. 40 questions (20 EN, 20 FR). Raw results:
`qa/ask_eval_gemma-4-26b-a4b-it.json`, `qa/ask_eval_glm-4.7-flash.json`.
Figures were read against their sources by Claude (the session that ran the evaluation), not yet by a person.
The README requires a person's read; that sign-off is still open.

## Defect found and fixed before the runs below

The first Gemma run returned an empty answer for 39 of 40 questions (the 40th was an HTTP 503).
Gemma 4 has a built-in thinking mode; with the 400-token output cap its reasoning used the whole budget.
Fixed in `web/worker/src/models.ts` with `chat_template_kwargs: { enable_thinking: false }`, as in Cloudflare's own
example (https://developers.cloudflare.com/workers-ai/get-started/workers-wrangler/). The runs below are after the fix.

## Results

| | gemma-4-26b-a4b-it | glm-4.7-flash |
|---|---|---|
| Matched expectation | 32 / 40 | 33 / 40 |
| Answers shown | 22 | 23 |
| Sources only, `no_match` | 10 | 10 |
| Sources only, `unchecked` | 8 | 7 |
| Checker failure rate (unchecked / attempts) | 8 / 30 | 7 / 30 |
| Off-topic questions refused (4 `no_match` questions) | 4 / 4 | 4 / 4 |
| Median response time | 2.7 s | 2.7 s |
| **Wrong figures in shown answers** | **1** | **1** |

### The wrong figure (both models)

Question "Que finance le PARI CNRC?". Both models wrote that Budget 2026 proposes "65, 107, 126 et 298" for NRC IRAP
clean technology. The source is a Budget 2026 table row, stored as one line of cells:
`… | 65 | 107 | 126 | – | 298 | …` (`policy:budget2026:fr-chap1-fr:52`). The cells are yearly amounts, a year with no
amount, and **298 is the total**, in millions of dollars. The answer presents 298 as a fourth yearly amount and drops
the unit. Every digit was in the cited entry, so the checker passed it.

**Fixed after the runs:** a number found only in a table row of a policy passage now fails the check and the answer
falls back to sources (`web/worker/src/check.ts`, `inTableRow`; tests in `check.test.ts`). The same answer would now
be shown as sources only. A re-run is needed to confirm a zero count.

### Other notes from reading every shown answer

- Sherbrooke, STEM share: "5,6 (2021)" is the card's value but the answer drops "%". Not a wrong number, but the unit
  is missing. The checker does not require a card's unit label to be repeated.
- "près de 44 milliards de dollars" (Gemma, Strategic Response Fund): supported by `policy:budget2026:fr-chap2-fr:17`,
  which names the Fonds de réponse stratégique among the programs.
- Every other figure (GDP per person St. John's and Montréal, research works per 100k Saskatoon and Québec, STEM share
  Kitchener - Cambridge - Waterloo, VC British Columbia YTD Q3 2026, R&D share Quebec and Ontario, chain diagnoses
  Halifax and Trois-Rivières, Science percentiles St. John's and Montréal, Strategic Response Fund 1 milliard sur six
  ans) matches its cited card or passage with its period.
- Two answers say "The provided entries do not state …" with citations instead of NO_ANSWER (NRC IRAP in English,
  city-level VC). They contain no figures. The English IRAP page was not in the corpus at the time of these runs; both IRAP pages were added after them
  (docs/FOLLOW_UP_SOURCES.md rows 1-2).

### Checker rejections (all safe; no wrong figure among them)

- "strengthen" read as a change over time (Global Innovation Clusters, Strategic Response Fund) — wording from the
  program's own description.
- A list numbered "4" or "10" read as a figure (method questions).
- `unknown id in cma:421:vc_per_capita:fr`: the model invented a card id. Correctly rejected.
- "Quelle ville a le plus de brevets?": ranking language or a dropped denominator. Correctly rejected.

### French

French answers were in French, cited French entries and kept French number formatting (63 925, 5,6, 1 milliard).
The Sherbrooke answer dropped "%" (above).

### Relevance threshold

The best similarity of off-topic questions was 0.402, 0.405, 0.549 and 0.550; the lowest in-scope answer scored 0.520.
The ranges overlap. A threshold of 0.56 would reject every off-topic question before generation but would turn
11 in-scope questions (mostly method questions) into sources only. At the current 0.45, the two 0.55 off-topic
questions reach the model, and both models replied NO_ANSWER for them. `MIN_SCORE` stays 0.45.

### Spend

The Worker's KV counter for 2026-12-06 read 5,247 estimated Neurons after these runs, including the failed first
Gemma run (2,433). Indexing the corpus was about 1,450 more (estimate printed by the loader). The two valid runs used
about 2,800 estimated Neurons for 80 questions, about 35 per question. These are the Worker's estimates from published
rates, not Cloudflare's billed figures.

### Not measured

Language of the listed sources per answer: `run.ts` records only the number of sources, not their ids. Adding the ids is
a follow-up for the next run.

## Decision

Neither model is chosen yet: the rule is zero wrong figures, and each had one before the table-row fix.
`GEN_MODEL` stays `@cf/google/gemma-4-26b-a4b-it` and `MIN_SCORE` stays 0.45. Next: re-run both models on a new UTC day
with the fixed checker. If the wrong-figure count is zero, choose by French quality, then Neurons per answer, and have a
person sign off this file.
