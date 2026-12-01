# Tri-agency grants: institution crosswalk (SPEC F5, F6, F7)

`pipeline/builders/grants.py` (part of `run_phase3`, no network) attributes NSERC, SSHRC and CIHR
payments to the institution that received them, then to that institution's CMA/CA and economic region:

council payee name → OpenAlex institution (`data/raw/openalex/institutions_ca.json`) → CMA/CA and ER
polygon (`pipeline.sources.openalex_cma.assign_cmas` / `assign_ers`).

Outputs, in `data/processed/grants/`: `crosswalk.json` (one row per council and payee: dollars, OpenAlex
match, method, CMA/CA, ER) and `audit.json` (dollars by outcome, match rate, F5 verdict, largest unmatched
payees). Only institution totals are stored, never the names of individual award holders.

**Nothing is displayed.** The federal reach layer stays hidden in `layers.json`: F10 (population-weighted
FSA mapping) is still open, and the match rate below has not had the independent audit F5 asks for.

## Rules applied

- **F6:** annual payments only: NSERC `AwardAmount` and SSHRC `Amount` per fiscal-year file, and CIHR
  `AmountPaidFY`. Multi-year totals are never used.
- **F7:** SSHRC's file also holds tri-agency programmes run by TIPS (Research Support Fund, CFREF, Canada
  Research Chairs, NFRF, CBRF, CERC). They form their own `TIPS` row, not SSHRC research grants. Every
  council uses the same window, fiscal 2021-22 to 2024-25.
- **F5:** each match records its method:
  - `exact`: the folded name equals an OpenAlex name or alternative name.
  - `variant`: one side of "Name (Other name)", or the name without " - City".
  - `hand`: a short checked table, `HAND` in the builder.

  When two OpenAlex records share a name, a match is made only if the payee's own name contains the city
  of exactly one of them. There is no guessing. Payees abroad, and awards with no institution (SSHRC
  "Grantee" fellowships, CIHR "Direct payment to individual"), are reported separately. They are not
  dropped.
- Each file is decoded by its real character set. Several are Windows-1252 (see
  [PRESERVATION.md](PRESERVATION.md)); reading those as UTF-8 would turn "Université" into "Universit�"
  and lose the match.

## Result (build of 2026-11-30, fiscal 2021-22 to 2024-25, $ millions)

| Council | Total | Outside Canada | No institution named | Matched, of named Canadian payees | Unmatched | In a CMA/CA |
| --- | --- | --- | --- | --- | --- | --- |
| NSERC | 5,363.4 | 52.7 | 0.0 | 99.66% | 17.9 | 5,238.9 |
| SSHRC | 1,569.9 | 23.8 | 51.7 | 99.83% | 2.6 | 1,482.3 |
| TIPS | 2,760.3 | 0.0 | 0.1 | 99.97% | 0.9 | 2,739.4 |
| CIHR | 5,061.8 | 37.3 | 0.1 | 99.57% | 21.6 | 4,994.6 |

Every council clears the F5 threshold of 98%. `pipeline/verify/test_grants.py` fails the build if one
drops below it. The largest unmatched payees are listed in `audit.json`:

- **INRS ($10.4M at CIHR):** left unmatched on purpose. INRS is a network headquartered in Québec City,
  with research centres in Montréal, Laval and Varennes. Booking it all to Québec City would repeat the
  headquarters bias the spec warns about.
- **MEDTEQ:** has no OpenAlex record.
- **Small community organisations:** each is listed in `audit.json`.

The "In a CMA/CA" column is lower than the matched total because some matched institutions sit outside
every CMA/CA. Those dollars count toward their economic region instead.

## Credit

The approach is adapted from [canciv](https://github.com/suhailkhalid/canciv) by Suhail Khalid (MIT), a
Canadian port of Andrej Karpathy's usaciv (MIT). It contributes accent-folded name matching, the TIPS
programme list and the idea of a hand crosswalk; several `HAND` spellings follow canciv's `CROSSWALK`.
This atlas differs in four ways:

- It uses OpenAlex as the reference, rather than Wikidata.
- It covers four fiscal years, not only the latest.
- It detects each file's character set instead of decoding everything as UTF-8 with replacement
  characters.
- It records the method used for every match.
