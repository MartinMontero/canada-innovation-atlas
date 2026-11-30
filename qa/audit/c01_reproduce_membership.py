"""c01: reproduce N1/N2 membership offline and compare with the stored OpenAlex files.

No network. Re-runs assign_cmas / assign_ers / umbrellas / government_excluded from
pipeline/sources/openalex_cma.py on data/raw/openalex/institutions_ca.json and
checks the stored government_excluded, umbrellas_excluded and queried_ids.
"""
import json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
from pipeline.sources import openalex_cma as oc
from pipeline.sources.science_grants import works_2021_2025

inst = json.load(open(os.path.join(ROOT, "data/raw/openalex/institutions_ca.json"), encoding="utf-8"))
by_id = {oc.short(i): i for i in inst}
cma, names = oc.assign_cmas(inst)
er, er_names = oc.assign_ers(inst)
umb = oc.umbrellas(by_id, cma)
gov = oc.government_excluded(by_id, cma, names)
C = json.load(open(os.path.join(ROOT, "data/raw/openalex/cma_distinct_works_2021_2025.json"), encoding="utf-8"))
E = json.load(open(os.path.join(ROOT, "data/raw/openalex/er_distinct_works_2021_2025.json"), encoding="utf-8"))
print("gov recomputed", len(gov), "stored", len(C["government_excluded"]), "same keys:", set(gov) == set(C["government_excluded"]))
print("umb recomputed", len(umb), "stored", len(C["umbrellas_excluded"]), "same keys:", set(umb) == set(C["umbrellas_excluded"]))
print("ER file gov/umb identical to CMA file:", E["government_excluded"] == C["government_excluded"], E["umbrellas_excluded"] == C["umbrellas_excluded"])
excluded = set(umb) | set(gov)
for label, assign, rows, key in (("CMA", cma, C["cmas"], "cmauid"), ("ER", er, E["ers"], "eruid")):
    members = {}
    for iid, c in assign.items():
        if c and iid not in excluded and works_2021_2025(by_id[iid]) > 0:
            members.setdefault(c, []).append(iid)
    bad = 0
    for r in rows:
        ids = sorted(members.get(r[key], []), key=lambda k: -works_2021_2025(by_id[k]))
        if len(ids) != r["institutions"] or set(ids[:100]) != set(r["queried_ids"]):
            bad += 1; print("  mismatch", label, r[key], r["name"], len(ids), r["institutions"])
        if any(q in excluded for q in r["queried_ids"]):
            bad += 1; print("  excluded id queried", label, r[key])
    missing = sorted(set(members) - {r[key] for r in rows})
    print(f"{label}: rows={len(rows)} member-units={len(members)} mismatches={bad} units-with-members-but-no-row={missing}")
# multi-hit check
import collections
