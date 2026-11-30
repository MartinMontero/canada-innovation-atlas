"""c10: re-check of M1-M3 (section 14). No network."""
import hashlib, json, math, os, sys, collections
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
from shapely.geometry import Point
from pipeline.sources import openalex_cma as oc
from pipeline.sources.science_grants import works_2021_2025 as w
J = lambda p: json.load(open(os.path.join(ROOT, p), encoding="utf-8"))
inst = J("data/raw/openalex/institutions_ca.json"); by_id = {oc.short(i): i for i in inst}
cma, names = oc.assign_cmas(inst); er, ern = oc.assign_ers(inst)
C = J("data/raw/openalex/cma_distinct_works_2021_2025.json"); E = J("data/raw/openalex/er_distinct_works_2021_2025.json")

print("== M3: unlocated ==")
U = C.get("unlocated_excluded", {})
print("stored CMA unlocated:", len(U), sum(v["own_works_2021_2025"] for v in U.values()), "| ER file identical:", E.get("unlocated_excluded") == U)
re_u = oc.unlocated(by_id); print("recomputed unlocated equals stored:", set(re_u) == set(U))
for k, v in sorted(U.items(), key=lambda x: -x[1]["own_works_2021_2025"]):
    print(f"  {k:12s} {v['own_works_2021_2025']:5d} {v['display_name'][:55]:55s} city={v['geo_city']}")
excl = set(C["government_excluded"]) | set(C["umbrellas_excluded"]) | set(U)
q = {i for r in C["cmas"] for i in r["queried_ids"]} | {i for r in E["ers"] for i in r["queried_ids"]}
print("unlocated ids queried anywhere:", sorted(set(U) & q))
# membership reproduction with the new exclusion set
for lab, assign, rows, key in (("CMA", cma, C["cmas"], "cmauid"), ("ER", er, E["ers"], "eruid")):
    mem = collections.defaultdict(list)
    for iid, c in assign.items():
        if c and iid not in excl and w(by_id[iid]) > 0: mem[c].append(iid)
    bad = sum(1 for r in rows if len(mem[r[key]]) != r["institutions"] or
              set(sorted(mem[r[key]], key=lambda k: -w(by_id[k]))[:100]) != set(r["queried_ids"]))
    print(f"{lab}: rows={len(rows)} units-with-members={len(mem)} membership mismatches={bad} missing rows={sorted(set(mem)-{r[key] for r in rows})}")
# escapes: centroid-like geocodes not caught by the city-name rule
print("\nPossible escapes: records with works whose city looks like a region, or 'Québec' city far from Québec City:")
QC = (46.81, -71.21)
for k, i in by_id.items():
    g = i.get("geo") or {}; c = (g.get("city") or "")
    if k in U or w(i) == 0: continue
    if c in ("Québec", "Quebec City") and g.get("latitude") is not None:
        d = math.hypot(g["latitude"] - QC[0], (g["longitude"] - QC[1]) * math.cos(math.radians(46.8))) * 111
        if d > 40: print(f"  far 'Québec': {k} {w(i)} {i['display_name'][:50]} d={d:.0f} km -> ER {ern[er[k]]['name'] if er[k] else None}")
    if any(s in c for s in ("Province", "Territor", "Labrador", "Island", "Columbia", "Brunswick", "Scotia", "Région", "Region", "County", "District")):
        print(f"  region-like city: {k} {w(i)} {i['display_name'][:50]} city={c} -> CMA {names[cma[k]]['name'] if cma[k] else None} | ER {ern[er[k]]['name'] if er[k] else None}")
# coordinates shared by records with different city names (centroid signature)
byxy = collections.defaultdict(set)
for k, i in by_id.items():
    g = i.get("geo") or {}
    if g.get("latitude") is not None: byxy[(round(g["latitude"], 3), round(g["longitude"], 3))].add(g.get("city"))
for xy, cs in byxy.items():
    if len(cs) > 2: print("  shared point with several city names:", xy, sorted(map(str, cs))[:6])
Mer = {r["id"]: r for r in J("data/processed/metrics/er.json")}
b = Mer["4840"]["metrics"]
print("Banff-Jasper-RMH:", b["science_works_2021_2025"]["value"], b["science_works_per_100k"]["value"])
vals = sorted(((r["metrics"]["science_works_per_100k"]["value"], k) for k, r in Mer.items() if r["metrics"]["science_works_per_100k"]["status"] == "ok"), reverse=True)
print("  rank:", [k for _, k in vals].index("4840") + 1, "of", len(vals))
amii = "I4405260365"; print("Amii in unlocated:", amii in U)

print("\n== M2: minimum works for share ==")
for lvl in ("cma", "er"):
    M = J(f"data/processed/metrics/{lvl}.json"); S = J(f"data/processed/scores/{lvl}.json")
    bad = [r["name"] for r in M if "science_works_2021_2025" in r["metrics"] and
           ((r["metrics"]["science_works_2021_2025"]["value"] < 200) != (r["metrics"]["science_top10_share_pct"]["status"] == "na"))]
    ranked = S["indicators_ranked"].get("science_top10_share_pct")
    print(f"{lvl}: units with works<200 but share not na (or vice versa): {bad}; share ranked over {ranked}")
    sc = {r["id"]: r for r in S["regions"]}
    rows = []
    for r in M:
        mm = r["metrics"]
        if "science_works_2021_2025" not in mm or r["id"] not in sc: continue
        st = sc[r["id"]]["stages"]["science"]
        rows.append((mm["science_works_2021_2025"]["value"], r["name"], st["score"], st["indicators"], st["strong"]))
    rows.sort()
    for x in rows[:6] + [y for y in rows if y[4] and y[0] < 2000]:
        print(f"  D={x[0]:6d} {x[1][:34]:34s} stage={x[2]} strong={x[4]} {x[3]}")
    # stage for units without share uses only works per 100k: check share-less units marked strong
    print("  strong science with works<1000:", [(x[1], x[0], x[2]) for x in rows if x[4] and x[0] < 1000])
# near-threshold noise: 95% CI half-width on share for 200 <= D < 500
for lvl in ("cma", "er"):
    M = J(f"data/processed/metrics/{lvl}.json")
    near = [(r["name"], r["metrics"]["science_works_2021_2025"]["value"], r["metrics"]["science_top10_share_pct"]["value"]) for r in M
            if "science_works_2021_2025" in r["metrics"] and 200 <= r["metrics"]["science_works_2021_2025"]["value"] < 500]
    print(f"{lvl} 200<=D<500:", [(n, d, s, round(196 * math.sqrt(s / 100 * (1 - s / 100) / d), 1)) for n, d, s in near])

print("\n== M1: bundle ==")
sc = J("web/public/data/science_context.json")
print("gov", sc["government"]["records"], sc["government"]["own_works_2021_2025"], "umb", sc["umbrellas"]["records"], sc["umbrellas"]["own_works_2021_2025"],
      "unloc", sc["unlocated"]["records"], sc["unlocated"]["own_works_2021_2025"], "cap", sc["top_n_cap"])
print("matches raw:", sc["government"]["records"] == len(C["government_excluded"]),
      sc["government"]["own_works_2021_2025"] == sum(v["own_works_2021_2025"] for v in C["government_excluded"].values()))
for u in ("505", "421", "535", "205", "935", "835", "602", "995", "990", "462", "001"):
    print(f"  by_cma[{u}]:", sc["by_cma"].get(u))
print("by_cma keys that are not CMA ids in regions:", [k for k in sc["by_cma"] if k not in {r['id'] for r in J('data/processed/metrics/cma.json')}])
print("ER-level disclosure in bundle (by_er or similar):", [k for k in sc if "er" in k.lower()])
lay = J("web/public/data/layers.json")["science"]; print("science layer:", lay)
man = {d["local_path"]: d for d in J("data/manifest.json")["datasets"]}
for p in ("data/raw/openalex/cma_distinct_works_2021_2025.json", "data/raw/openalex/er_distinct_works_2021_2025.json"):
    h = hashlib.sha256(open(os.path.join(ROOT, p), "rb").read()).hexdigest()
    print(p, "manifest sha match:", man[p]["sha256"] == h, man[p]["fetched_at"])
print("generated_at", C["generated_at"], E["generated_at"])
