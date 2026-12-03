# "Ask the atlas" chatbot: design

Status: design approved section by section by the owner on 2026-12-03. Implemented on branch `ask-the-atlas`; public
release is gated on the owner's Cloudflare setup, the live evaluation and the independent audit (see `docs/CHAT.md`).

Authority: the second owner-approved exception to the no-backend rule, recorded in `CLAUDE.md` (Code conventions).
Everything here stays inside that exception: Cloudflare bindings only, no third-party API keys, no invented figures,
no logging of questions or answers.

## 1. Goal and decisions

A side panel where a visitor asks a question in English or French and gets a short answer in which every sentence
cites the atlas's own data, its method notes, or an approved policy document. When the answer cannot be checked, the
panel shows the matching sources instead of an answer. Modelled on the production path of AbandonaBA
(Workers AI + Vectorize + D1 + KV, retrieve, rank, gate).

| Decision | Choice (owner, 2026-12-03) |
| --- | --- |
| Scope of knowledge | Atlas data and methods, plus policy documents |
| Policy list | Claude proposes a starter list; the owner approves it before anything is indexed (§5.3) |
| Cost | Workers AI free allowance only. When it runs out, sources-only answers until 00:00 UTC |
| Interface | Side panel that knows the selected region and lens |
| Approach | Fact cards plus document passages, hybrid retrieval, generated answer checked before display |

Not in scope: fine-tuning or hosting our own model (the Barcenas-8B idea was dropped: it is a Spanish-law fine-tune of
Llama 3.1 8B and the free plan cannot host custom weights); conversation memory across visits; CAIN directory data
(its terms forbid scraping, redistribution and AI use without written permission).

## 2. Platform facts (checked in Cloudflare docs, 2026-12-02)

- **Free allowance:** 10,000 Neurons per day on both Workers Free and Paid; resets 00:00 UTC. Beyond it, Free plan
  requests fail with an error. We never upgrade for this feature (decision above).
- **Embeddings:** `@cf/baai/bge-m3`, multilingual (100+ languages), the model AbandonaBA uses. 1,024 dimensions;
  confirm from the model page when the Vectorize index is created, because index dimensions cannot change later.
- **Generation:** candidates available on the Free plan are `@cf/zai-org/glm-4.7-flash` (multilingual, 131k context)
  and `@cf/google/gemma-4-26b-a4b-it`. The Llama 3.2 1B/3B models reached planned deprecation on 2026-11-20 and are
  excluded. The model is chosen by the evaluation in §7 item 4 (French quality and checker pass rate first, then Neurons
  per answer). The model id lives in one constant.
- **Routing:** the site is an assets-only Worker today. Adding `main` with
  `assets.run_worker_first = ["/api/*"]` sends only `/api/*` to the Worker; every other path is still served as a
  static asset without running code.

**Budget per answer** (to be computed in the plan from each model's published Neuron rates): one query embedding plus
one generation of about 2,500 input and 300 output tokens. The Worker keeps a daily Neuron estimate in KV and switches
to sources-only before the allowance is reached (§6).

## 3. Components

Each unit has one job and can be tested alone.

| Unit | Path | Job |
| --- | --- | --- |
| Policy fetcher | `pipeline/sources/policy_docs.py` | Downloads approved policy documents to `data/raw/policy/`, appends manifest entries (URL, status, SHA-256, retrieved date, licence). Same rules as every source script: descriptive User-Agent, stop and log on 403/404. |
| Corpus builder | `web/worker/corpus/build.ts`, run by `pipeline/builders/chat_corpus.py` | Reads only `web/public/data/`, `docs/`, the site's guide and label files, and policy passages built from `data/raw/policy/` (`pipeline/builders/policy_passages.py`); writes `data/processed/chat/corpus.jsonl`. Written in TypeScript so cards use the site's own `formatMetric` and match the map character for character. Runs in `run_phase3`, no network. |
| Index loader | `web/worker/scripts/load_index.ts` | Embeds new or changed entries (by hash) with Workers AI, upserts to Vectorize and D1, deletes removed ids. Run by the owner with their Cloudflare login; never in CI. |
| Worker | `web/worker/src/` | `POST /api/ask`: validate, rate-limit, retrieve, gate, generate, check, respond. |
| Checker | `web/worker/src/check.ts` | Pure function: answer text + cited entries → pass or a list of failures. No I/O. |
| Panel | `web/src/components/AskPanel.tsx` | Question box, suggested questions, answer with numbered citations, source list; clicking a map source selects that region. |

### Request and response

```
POST /api/ask
{ "question": string (≤ 500 chars), "lang": "en" | "fr", "region": uid | null, "lens": layer id | null }

200 { "mode": "answer",  "text": string, "citations": [Source], "sources": [Source] }
200 { "mode": "sources", "reason": "no_match" | "unchecked" | "allowance" | "busy" | "error", "sources": [Source] }
429 { "mode": "sources", "reason": "rate_limited", "sources": [] }

Source = { "n": int, "id": string, "label": "Atlas data" | "Atlas method" | "Policy document",
           "title": string, "url": string, "vintage": string, "region": uid | null,
           "level": "cma" | "er" | "pr" | null }
```

### Request flow

1. Validate the body; reject unknown `lang`, oversize questions, unknown region or lens ids.
2. Rate limiter binding keyed on a hash of the client IP (not stored).
3. Embed the question; query Vectorize (top 20) and D1 full-text search (top 20); merge by reciprocal rank.
4. Add the fact cards for the selected region and lens, if any, so "here" questions have the right cards.
5. Relevance gate: if the best vector score is below the threshold set in §7 item 4, return `sources` / `no_match`.
6. Generate with the top 8 entries, each shown to the model as `[id] text`. The prompt requires one or more `[id]`
   citations per factual sentence and forbids numbers not in the entries.
7. Check (§4). Pass → `answer`. Fail → `sources` / `unchecked`, listing the retrieved entries.

## 4. The checker

The checker decides whether an answer may be shown. It is deterministic and has its own test table.

1. **Every factual sentence cites.** Each sentence except a short framing clause carries at least one `[id]`, and every
   cited id was among the entries given to the model. An unknown id fails the answer.
2. **Every number is in a cited entry.** Numbers in the sentence are extracted and normalised (EN and FR separators,
   `%`, `$`, `M`/`B`/`k`, "million"/"milliard", spelled-out years) and must match a number in one of that sentence's
   cited entries after the same normalisation. Rounding is allowed only to the precision the entry itself shows on
   the site.
3. **Estimates stay estimates.** A number that is `≈` or `is_estimated` in its entry keeps the `≈` in the answer, and
   the sentence may not call it measured or exact.
4. **N/A is never a number.** If the cited card says N/A or "Not available" for a measure, the answer may not give a
   value, a zero or a rank for it.
5. **No ranks or comparisons the cards do not state.** "Highest", "first", "more than" are allowed only when the cited
   cards carry the rank or both values.

Any failure → sources only. The checker never edits an answer into compliance.

## 5. Corpus

`corpus.jsonl`, one entry per line:
`{ id, kind, lang, title, text, url, vintage, region, level, measure, layer, status, value, licence, hash }`.
Vectorize ids are limited to 64 bytes, so each entry is stored under `vid` = the first 40 hex characters of
SHA-256(`id`); D1 maps `vid` back to the entry.

### 5.1 Fact cards (kind `card`)

One card per region and displayed measure, built from the published bundle in `web/public/data/`, so the bot can
only see what the map shows.

- Regions: 152 CMA/CA, 76 ER, 13 provinces and territories.
- Content: measure name as the site labels it, value with unit, period, source table id, rank among peers where the
  site shows one, the site's caveats, `≈` / estimated / N/A flags, and the chain diagnosis where displayed.
- Layers the gate hides are excluded. A layer that is switched off later disappears from the corpus at the next
  build and from the index at the next load.
- English and French cards from the site's own label files; official French names unchanged.

### 5.2 Method passages (kind `method`)

200–400-word passages from the site guide (`guide.ts`), "Reading the numbers", the caveats, and `docs/STAGES.md`,
`docs/GRANTS.md`, `docs/PRESERVATION.md`. Each keeps its heading path and a link to the page or doc section.

### 5.3 Policy passages (kind `policy`)

Passages from approved documents, with title, publisher, date, `url#anchor` and licence. Tables are kept whole with
their captions. A figure from a policy document is cited as that document's figure, never merged with atlas data.

**Proposed starter list, for owner approval.** Nothing is fetched until the owner approves it; licences are confirmed
on each site at fetch time and recorded in the manifest. Federal pages are reproduced under the Government of Canada
terms and conditions unless a page says otherwise.

| # | Document | Publisher | Why |
| --- | --- | --- | --- |
| 1 | Budget 2026 report, innovation, science and industrial-policy chapters | Finance Canada | Current federal commitments (for example the Strategic Response Fund that succeeds SIF) |
| 2 | Strategic Innovation Fund program pages and streams | ISED | Explains the federal reach layer's SIF agreements |
| 3 | Global Innovation Clusters program page | ISED | Same, for clusters |
| 4 | NRC Industrial Research Assistance Program pages | NRC | Same, for IRAP |
| 5 | Canada Research Chairs and Canada Excellence Research Chairs program pages | Tri-agency Institutional Programs Secretariat | Explains the research-chairs indicator |
| 6 | NSERC, SSHRC and CIHR award-data descriptions | The three councils | Explains council-grant indicators |
| 7 | Definitions and notes for each StatCan table the atlas uses | Statistics Canada | Explains what each measure counts |
| 8 | CIPO patent open-data description | CIPO | Explains the patents layer and its snapshot |

Budget figures quoted from summaries in earlier research are not used; only text fetched from budget.canada.ca is.

### 5.4 Build rules

- Rebuilt in every Phase 3 run; ids are stable (`card:<level>:<uid>:<measure>:<lang>`, with `chain` as the measure
  for the chain diagnosis; `method:<doc>:<anchor>:<lang>`; `policy:<doc>:<anchor>`), hashes change only when text
  changes.
- Pytest checks: every card number appears in the bundle; no card for a hidden layer; every entry has a URL and
  vintage; no entry exceeds the embedding model's input limit.

## 6. Failure handling

| Situation | What the visitor sees |
| --- | --- |
| No entry passes the relevance gate | "The atlas has nothing on that" and suggested questions |
| Checker fails | The retrieved sources, with "Here is what the atlas has on this" |
| Daily Neuron estimate near the allowance, or Workers AI returns a quota error | Sources only, from D1 full-text search (no Neurons), with "Answers resume at 00:00 UTC" |
| Rate limit | A plain "Too many questions, try again in a minute" |
| Any other error | Sources only if D1 works, otherwise a plain error message |

**Privacy:** no question, answer or IP is written anywhere. Workers observability logs are off for this Worker. KV
holds only the day's Neuron estimate. Workers AI models used must show "Zero data retention" on their model page;
a model without it is not used.

## 7. Testing and release

1. **Corpus tests** (pytest, part of the Phase 0+ gate): §5.4 checks.
2. **Checker table** (Vitest): at least 40 good and bad cases, including FR number formats, `≈`, N/A, invented ranks,
   unknown ids, uncited sentences.
3. **Worker tests** (plain Vitest; the handler takes its bindings as injected dependencies, so no Workers pool is
   needed): stub model and stub retrieval over a fixed mini-corpus; every row of the §6 table.
4. **Live evaluation:** about 40 questions, half French, run against the real models with the local index. Records,
   per candidate model: checker pass rate, answers judged wrong by a reader, Neurons per answer, and the relevance
   threshold that separates in-scope from out-of-scope questions. Results go in `qa/`.
5. **Release gate:** the panel is hidden on the public site until the live evaluation shows no wrong figure and an
   independent audit is recorded in `qa/VERIFICATION_REPORT.md`. Until then it is enabled only in local preview.

## 8. Items settled in the plan

- Neuron cost per answer, from the model pages' published rates: about 31 for gemma-4-26b and about 25 for
  glm-4.7-flash (reasoning off), plus under 1 for the bge-m3 query embedding. The Worker stops generating at an
  estimated 9,000 Neurons a day, leaving a margin under the 10,000 allowance.
- Deploy: at release, `npx wrangler deploy -c worker/wrangler.jsonc` from `web/` replaces `cf deploy ./dist`, since
  the Worker needs its bindings. Not run until the release gate in §7 item 5 passes.
- The owner approved the §5.3 list as proposed on 2026-12-03.
