"""f02 - Follow-up to f01: French text of the $50M+ agreements that name no site in English, and the GAF placement of
Loyalist Township (Umicore) against the K0H postal split. No builder import; grants.csv and the GAF read directly.
Run:  .venv\\Scripts\\python -I qa\\audit\\f02_site_followup.py <repo root>
"""
import csv
import io
import json
import os
import sys
import zipfile
from collections import defaultdict

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
out_lines = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    out_lines.append(s)


REFS = {"033-2024-2025-Q3-514896": "Dow", "033-2023-2024-Q3-514389": "Ultium CAM", "033-2021-2022-Q2-513663": "P&WC",
        "033-2024-2025-Q1-819430": "CMC", "033-2021-2022-Q4-816105": "ArcelorMittal", "033-2024-2025-Q4-820219": "Cohere",
        "033-2023-2024-Q2-514586": "Umicore", "033-2021-2022-Q2-816201": "CAE", "033-2024-2025-Q2-819534": "Linamar",
        "033-2024-2025-Q3-819849": "Ericsson", "033-2023-2024-Q1-819720": "AbCellera"}
csv.field_size_limit(10 ** 8)
latest = {}
with open(os.path.join(ROOT, "data", "raw", "open_canada", "432527ab-7aac-45b5-81d6-7597107a7013", "grants.csv"),
          encoding="utf-8-sig", newline="") as f:
    for r in csv.DictReader(f):
        if r["owner_org"] == "ic" and r["ref_number"] in REFS:
            a = int(r["amendment_number"] or 0)
            k = r["ref_number"]
            if k not in latest or a >= latest[k][0]:
                latest[k] = (a, r)
say("## French title/description (and any other English text) of $50M+ agreements without a named site")
for k, nm in REFS.items():
    r = latest[k][1]
    say(f"\n  {nm}: FR: {' '.join((r['agreement_title_fr'] + ' | ' + r['description_fr']).split())[:500]}")
    say(f"     expected results EN: {' '.join((r.get('expected_results_en') or '').split())[:300]}")

say("\n## Loyalist (Ontario) in the GAF, and the K0H split used for Umicore")
pop = defaultdict(int)
with zipfile.ZipFile(os.path.join(ROOT, "data", "raw", "population", "2021_92-151_X.zip")) as z:
    for r in csv.DictReader(io.TextIOWrapper(z.open("2021_92-151_X.csv"), encoding="latin-1")):
        if r["PRUID_PRIDU"] == "35" and "loyalist" in r["CSDNAME_SDRNOM"].lower():
            pop[(r["CSDNAME_SDRNOM"], r["CMAUID_RMRIDU"], r["CMANAME_RMRNOM"], r["ERUID_REIDU"])] += int(r["DBPOP2021_IDPOP2021"] or 0)
        if r["PRUID_PRIDU"] == "35" and r["CSDNAME_SDRNOM"].lower() in ("st. thomas", "new tecumseth"):
            pop[(r["CSDNAME_SDRNOM"], r["CMAUID_RMRIDU"], r["CMANAME_RMRNOM"], r["ERUID_REIDU"])] += int(r["DBPOP2021_IDPOP2021"] or 0)
for k, v in pop.items():
    say(f"  {k}: {v}")
fw = json.load(open(os.path.join(ROOT, "data", "processed", "fsa", "fsa_weights.json"), encoding="utf-8"))
say(f"  K0H weights: cma {fw['K0H']['cma']} er {fw['K0H']['er']}")
with open(os.path.join(ROOT, "qa", "audit", "f02_site_followup.out.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(out_lines) + "\n")
