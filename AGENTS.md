# AGENTS.md

Instructions for any coding agent working in this repository.

1. Read [CLAUDE.md](CLAUDE.md). Its rules bind every agent, not only Claude: no invented statistics, missing is N/A,
   provenance for every figure, no network in builders, no secrets in git.
2. Read [docs/HANDOFF.md](docs/HANDOFF.md) for the architecture, commands, deploy procedure and known pitfalls.
3. Take work from [docs/MISSING_WORK.md](docs/MISSING_WORK.md), and update it in the same change.

Gates before every push: `python -m pytest pipeline/verify -q` and `cd web; npm run build`.
Never run `npm run deploy:workers` or `cf deploy ./dist`: they remove "Ask the atlas" from the live site.
