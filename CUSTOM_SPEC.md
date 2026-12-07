# CUSTOM_SPEC.md

Source: the project owner's Google Doc "Planning for a Canadian atlas of innovation" (Drive file `1MyR0fYidaXRnD_JoqjvJcKesxj7R5hvO_tCGXzAFHQI`), read 2026-11-29 through the Google Drive connector. Checked again 2026-12-06 through the same connector: the doc was last modified 2026-11-30T02:38:13Z, four minutes after it was created, and this summary still matches it (one wording fix in item 3).

The doc holds a copy of the launch post by the author of atlasofinnovation.eu. Its title restates the goal for Canada: **region by region, show where Canada turns science into companies, and where that chain breaks.** Below is a summary of what the doc asks for. The Canadian equivalents are proposals, merged into `docs/SPEC.md` §2.1.

## What the EU atlas does, per the doc

1. **Three maps.**
   - **Innovation analysis**, with four layers:
     - where top researchers are, by ERC grants
     - where European Innovation Council-funded companies are (grants and EIC Fund equity), plus Scaleup Europe Fund investments
     - where Horizon Europe money goes for AI, quantum, chips and six other technologies
     - startups, fast-growing firms, patents and R&D spending
   - **Economy map** in Civilization style, like Karpathy's: gold, production, food and wonders, from the same public data.
   - **Atlas of AI (beta):** AI data centres, compute, talent and AI use.
2. **Public data only.** Mainly Eurostat, the European Commission and OpenAlex.
3. **Findings** stated as short, concrete regional facts (for example, which cities have the most companies funded by the EIC Accelerator programme, and per-capita leaders).
4. **Known limit stated openly.** No open dataset has recent regional startup counts, so the map estimates them from older regional data plus a newer national scoreboard. The "How to read" page explains the method.
5. **Disclaimer.** A personal project, not an official product.
6. **Feedback.** Readers can send a suggestion from the "How to read" page.

## Requirements for the Canadian atlas

| # | Requirement | Canadian equivalent (proposed) |
|---|---|---|
| C1 | Three maps: Innovation, Economy (4X), Atlas of AI (beta) | Innovation and Economy are already in SPEC. **Atlas of AI is new.** |
| C2 | Top-researcher layer | Canada Research Chairs, Canada Excellence Research Chairs, and CIFAR AI Chairs by host institution → CMA/ER |
| C3 | Innovation-council company layer | NRC-IRAP, SIF, and BDC Capital / Canada Growth Fund equity (SPEC Track 2) |
| C4 | Technology-area funding layer (AI, quantum, chips + others) | Federal grants and contributions by technology area from Proactive Disclosure, tagged to the Pan-Canadian AI Strategy, National Quantum Strategy, semiconductors and others |
| C5 | Startups, fast-growing firms, patents, R&D | SPEC Track 1 (already covered) |
| C6 | Atlas of AI: data centres, compute, talent, AI use | Compute: Canadian Sovereign AI Compute Strategy sites; talent: AI chairs, AI-related graduates/employment; use: StatCan business AI-adoption survey tables. **Sources to be identified in Phase 1.** |
| C7 | Findings cards with concrete regional facts | "Key Findings" cards, each computed from verified data. No hand-written numbers. |
| C8 | State the startup-count estimation limit | "How to read" explains any estimated startup counts; estimates carry `is_estimated: true` |
| C9 | Disclaimer | "Personal project, not an official Government of Canada, Statistics Canada, or ISED product." |
| C10 | Feedback | "Send a suggestion" link on the "How to read" page (static: mailto or a form URL chosen by the owner) |
