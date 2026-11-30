"""c08: manifest sha256/bytes for the OpenAlex science files; coverage_pct; the top-100 cap. No network."""
import hashlib, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
from pipeline.sources.science_grants import works_2021_2025 as w
man = json.load(open(os.path.join(ROOT, "data/manifest.json"), encoding="utf-8"))["datasets"]
for p in ("data/raw/openalex/cma_distinct_works_2021_2025.json", "data/raw/openalex/er_distinct_works_2021_2025.json",
          "data/raw/openalex/institutions_ca.json", "data/raw/openalex/institution_counts_2021_2025.json"):
    ents = [d for d in man if d["local_path"] == p]
    b = open(os.path.join(ROOT, p), "rb").read()
    h = hashlib.sha256(b).hexdigest()
    for d in ents:
        print(f"{p}: entries={len(ents)} manifest sha={str(d.get('sha256'))[:16]} file sha={h[:16]} match={d.get('sha256') == h} "
              f"bytes {d.get('bytes')} vs {len(b)} fetched_at={d.get('fetched_at')} data_year={d.get('data_year')} is_estimated={d.get('is_estimated')}")
C = json.load(open(os.path.join(ROOT, "data/raw/openalex/cma_distinct_works_2021_2025.json"), encoding="utf-8"))
E = json.load(open(os.path.join(ROOT, "data/raw/openalex/er_distinct_works_2021_2025.json"), encoding="utf-8"))
print("generated_at CMA", C["generated_at"], "ER", E["generated_at"])
for lab, rows in (("CMA", C["cmas"]), ("ER", E["ers"])):
    capped = [r for r in rows if r["institutions"] > r["institutions_queried"]]
    print(f"\n{lab}: rows={len(rows)} capped at 100: {len(capped)}; min coverage={min(r['coverage_pct'] for r in rows)}")
    for r in sorted(capped, key=lambda r: r["coverage_pct"]):
        print(f"  {r['name'][:36]:36s} inst={r['institutions']:4d} cov={r['coverage_pct']}% uncovered_own_works~{round(r['distinct_works_2021_2025']*(100/r['coverage_pct']-1))}")
# counts basis: institution_counts (works filter) vs counts_by_year for top institutions
ic = {d["id"]: d for d in json.load(open(os.path.join(ROOT, "data/raw/openalex/institution_counts_2021_2025.json"), encoding="utf-8"))}
inst = {i["id"].rsplit("/", 1)[-1]: i for i in json.load(open(os.path.join(ROOT, "data/raw/openalex/institutions_ca.json"), encoding="utf-8"))}
print("\ncounts basis (counts_by_year vs works filter) for 8 large institutions:")
for k in list(ic)[:8]:
    print(f"  {ic[k]['display_name'][:40]:40s} cby={w(inst[k])} filter={ic[k]['works_2021_2025']} ratio={w(inst[k])/ic[k]['works_2021_2025']:.3f}")
# distinct <= sum of member filter counts where all members have filter counts
viol = 0; checked = 0
for lab, rows in (("CMA", C["cmas"]), ("ER", E["ers"])):
    for r in rows:
        if all(q in ic for q in r["queried_ids"]):
            checked += 1
            s = sum(ic[q]["works_2021_2025"] for q in r["queried_ids"])
            if r["distinct_works_2021_2025"] > s:
                viol += 1; print("  upper-bound violation", lab, r["name"], r["distinct_works_2021_2025"], s)
print(f"distinct <= sum(member filter counts): checked {checked} rows, violations {viol}")
# CMA vs ER consistency: ER rows that equal a CMA (e.g. same members) should give the same count
cm = {frozenset(r["queried_ids"]): r for r in C["cmas"]}
same = [(r["name"], cm[frozenset(r["queried_ids"])]["name"], r["distinct_works_2021_2025"], cm[frozenset(r["queried_ids"])]["distinct_works_2021_2025"])
        for r in E["ers"] if frozenset(r["queried_ids"]) in cm]
print("ER rows with identical member sets to a CMA row (name, CMA, ER works, CMA works):", same)
