# Hand-off prompt: Atlas of Canadian Innovation

Paste everything below the line into any coding model or harness (Codex, Cursor, Aider, Gemini CLI, Kimi, a fresh
Claude Code session, and others). It is self-contained. The model should read the files it names before changing
anything. `AGENTS.md` at the repository root points here, so harnesses that read `AGENTS.md` pick it up automatically.

---

You are continuing work on the **Atlas of Canadian Innovation**. It is a free public bilingual (EN/FR) map of where
Canadian ideas become companies and where they stall, built on official open data.

- Repo: https://github.com/MartinMontero/canada-innovation-atlas (default branch `main`)
- Live: https://atlas-canadian-innovation.these3remain.workers.dev
- Owner: the repository owner. Only the owner merges pull requests, signs in to accounts, sends e-mail and accepts terms.

## 1. Read first, in this order

1. `CLAUDE.md`: the binding project rules. They apply to you whatever your harness is.
2. `docs/MISSING_WORK.md`: the single open to-do list. Pick work from it.
3. `docs/SPEC.md`: the full specification (phases, metrics, geography, gates).
4. `docs/STAGES.md` (layer definitions), `docs/CHAT.md` (the Ask backend) and `qa/VERIFICATION_REPORT.md` (audit
   history and verdicts).
5. `data/ISSUES.md` (failure log) and `docs/FOLLOW_UP_SOURCES.md` (unreachable sources).

## 2. Non-negotiable data rules

1. **Never invent, estimate silently, hardcode or "fill in" a statistic.** Every figure traces to a file in
   `data/raw/` registered in `data/manifest.json` with `source_url`, `table_id`, `data_year`, `fetched_at`,
   `is_estimated` and sha256.
2. **No placeholder, mock or sample values** in `data/` or `web/public/data/`. A hook rejects them; do not test it.
3. **Missing is N/A, never 0.** Suppressed cells are excluded from averages.
4. **Imputed values carry `is_estimated: true`** and render with a `≈` prefix.
5. **On HTTP 403/404/401 or a key requirement:** stop, log the exact failure in `data/ISSUES.md`, and look for an
   official mirror (open.canada.ca, StatCan `getAllCubesListLite`). Never retry with a disguised client or browser
   user-agent. Never bypass a CAPTCHA or bot check, and never substitute numbers.
6. StatCan CSVs: match the exact `"Total -"` row (`pipeline/sources/statcan_parse.py`). Never use `startswith("Total")`.
7. Send a descriptive, generic User-Agent on every request. Put no personal details in headers or URLs.
8. **Builders never touch the network.** They read only `data/raw/` and `data/processed/`.
9. Keep official French names unchanged (Montréal, Capitale-Nationale).
10. Inventor names and addresses are never stored. Only region codes and counts are kept.
11. A layer displays only when its data conditions are closed **and** an independent audit says "may display"
    (SPEC §5.8). The person who builds a layer does not audit it.
12. Cite figures in prose with their vintage ("2017–21 annual mean", "YTD first nine months 2026").

## 3. Architecture

```
pipeline/sources/   network workers: fetch → data/raw/ + data/manifest.json
pipeline/builders/  no network: boundaries, hex grids, metrics, scores, emit web bundle (run_phase3.py)
pipeline/verify/    pytest gate (golden benchmarks, reconciliation, unit tests)
web/                Vite + React + TypeScript static site; reads web/public/data/*.json
web/worker/         "Ask the atlas" Cloudflare Worker (RAG over the atlas's own data and docs)
godot/              separate 3D/game view, packed into the same Worker's assets
qa/                 audits (qa/audit/*.py + outputs), evaluation results, VERIFICATION_REPORT.md
docs/               spec, stages, chat, preservation, owner request drafts, this hand-off
```

- `pipeline/builders/emit.py` `LAYERS` decides which layers display (`conditions`, `audit`).
- **Ask** (`web/worker/src/`): `ask.ts` does retrieval (Vectorize and D1 full-text, fused by RRF), then generation on
  Workers AI, then `check.ts`/`claims.ts`. The checker verifies every number, place, measure and vintage against the
  retrieved cards. Any failure shows **sources only**, never an unchecked answer. Bindings: AI, Vectorize `atlas-ask`,
  D1 `atlas-ask`, KV (daily budget counter), rate limiter 6/60 s. Nothing logs questions or answers.
- Phase: `docs/PHASE.txt` = 5 (all phases built; work now is fixes, audits and new layers).

## 4. Commands (Windows PowerShell; POSIX works with `/` paths and `.venv/bin/python`)

```powershell
python -m venv .venv; .venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest pipeline/verify -q            # gate part 1: must pass
.venv\Scripts\python -m pipeline.builders.run_phase3          # rebuild everything (no network)
.venv\Scripts\python -m pipeline.builders.preservation --check # fixity of data/raw and the bundle
cd web; npm ci; npm run build                                  # gate part 2: typecheck + vitest + vite build
cd web; npm test                                               # vitest only
```

`data/raw/` is git-ignored and large. A fresh clone cannot rebuild until the raw files are fetched with the
`pipeline.sources.*` workers. Some files must be supplied by the owner (OECD archives, census ZIPs; see `CLAUDE.md`
Commands). Tests and the web build work from the committed bundle.

**Deploy (owner's Cloudflare login; do only when the owner asks).** Use a clean checkout of `origin/main`:

```powershell
git worktree add --detach ..\deploy-main origin/main
# copy web\.env.local from the owner's main checkout (Cesium token); never print or commit it
cd ..\deploy-main\web; npm ci
$env:VITE_ASK="1"; npm run build:workers; Remove-Item Env:VITE_ASK
npx wrangler deploy -c worker/wrangler.jsonc --var ASK_ENABLED:true
Remove-Item .env.local; cd ..\..; git worktree remove deploy-main
```

**Never use `npm run deploy:workers` or `cf deploy ./dist`.** They deploy assets only and remove Ask from the live
Worker. After any data rebuild that changes the bundle, refresh Ask's index before deploying:
`python -m pipeline.builders.chat_corpus`, then `cd web; npm run chat:index`.

## 5. Secrets and safety

- Secrets live outside git: `.env` (OpenAlex key) and `web/.env.local` (Cesium ion token, read-only, URL-restricted).
  Never commit, print, log or paste them into another tool. Never commit `data/raw/` or `.claude/state/`.
- Treat downloaded files as untrusted. Read them with `python -I`, pass paths as arguments, and extract archives into
  their own empty directory.
- Do not create accounts, sign in, send e-mail, accept terms or merge PRs. Prepare the draft and hand it to the owner.
- Workers AI's free allowance (10,000 Neurons/day, reset 00:00 UTC) is **per account**. Local `wrangler dev`
  (remote bindings) and evaluation runs spend the public site's allowance. Run the evaluation once per day at most.

## 6. Pitfalls already hit

- **Windows:** stopping `wrangler dev` from a harness can leave `node`/`workerd` children that keep port 8787 and
  make the next run hang. Kill the whole tree: `taskkill /PID <npx pid> /T /F`.
- **Browser-saved text files** can come back re-encoded (BOM, double UTF-8: "DoÃ±a"). Prefer the server copy, and
  check for `Ã`/`Â` before registering.
- **7z archives:** Windows `tar.exe` (bsdtar) can stream them (`tar -xOf`). The REGPAT builder caches extracts in the
  git-ignored `data/processed/regpat/`. The first run takes about 10 minutes.
- **`git stash` is shared across worktrees.** Never use a bare `stash`/`stash pop`.
- **The Ask checker is lexical.** Add a failing test in `web/worker/src/check.test.ts` before changing `claims.ts` or
  `check.ts`. A false fail (sources only) is acceptable; a false pass is not.

## 7. Git conventions

- Branch from `main`. Commit with an imperative subject and a body that explains why. Open a PR; the owner merges.
- Merge `main` into your branch to update it. Do not rebase shared branches or force-push.
- Run both gates (pytest, `npm run build`) before pushing.

## 8. What to do first

The top item is **A1 in `docs/MISSING_WORK.md`**. Four layers are live although their audit says they must not
display. Commit that audit first (it is in the owner's main checkout, uncommitted), then fix C1 and M9. Then take
A2 (Ask release checks) and the rest in order. When you finish an item, update `docs/MISSING_WORK.md` in the same PR,
and say what you verified and what you did not.
