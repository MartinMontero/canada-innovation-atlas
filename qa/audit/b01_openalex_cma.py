"""Round 2: adversarial checks on data/raw/openalex/cma_distinct_works_2021_2025.json (no API calls).

* re-assign every queried id by point-in-polygon on BOTH raw and processed CMA layers; flag ids outside their CMA
* excluded umbrellas never queried; known umbrella / HQ records: excluded or not, and their own vs lineage output
* bounds: max single own count <= distinct works <= sum of own counts of queried ids; top10 <= works
* CMA/CA coverage (which of the 152 have rows), names/labels, Ottawa-Gatineau single CMAUID
* per-100k (2025 pop) for the 10 audit regions + Saguenay + Québec, and national top-10 ranking
* dominance: CMAs where one non-education institution's own output exceeds 50% of distinct works
"""
import ast
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shapely.geometry import Point, shape  # noqa: E402
from shapely.strtree import STRtree  # noqa: E402
from common import RAW, ROOT, REGIONS, population  # noqa: E402

d = json.load(open(os.path.join(RAW, "openalex", "cma_distinct_works_2021_2025.json"), encoding="utf-8"))
inst = {i["id"].rsplit("/", 1)[-1]: i for i in json.load(open(os.path.join(RAW, "openalex", "institutions_ca.json"), encoding="utf-8"))}
pop = population(2025)


def own(i):
    return sum(c["works_count"] for c in i.get("counts_by_year", []) if 2021 <= c["year"] <= 2025)


def lineage_count(iid):
    return own(inst[iid])


def idx(path):
    feats = json.load(open(path, encoding="utf-8"))["features"]
    g = [shape(f["geometry"]) for f in feats]
    return STRtree(g), g, [f["properties"]["CMAUID"] for f in feats]


IDX = {"raw": idx(os.path.join(RAW, "boundaries", "cma_ca_2021.geojson")),
       "processed": idx(os.path.join(ROOT, "data", "processed", "boundaries", "cma_ca_2021.geojson"))}


def where(k, iid):
    geo = inst[iid].get("geo") or {}
    if geo.get("latitude") is None:
        return set()
    t, g, u = IDX[k]
    p = Point(geo["longitude"], geo["latitude"])
    return {u[j] for j in t.query(p) if g[j].covers(p)}


rows = d["cmas"]
umb = d["umbrellas_excluded"]
print(f"rows={len(rows)} umbrellas={len(umb)} outside={d['institutions_outside_cma_ca']}")
bad_place = []
queried_umb = []
bounds = []
raw_vs_proc = 0
for r in rows:
    q = r["queried_ids"]
    for iid in q:
        wp, wr = where("processed", iid), where("raw", iid)
        if r["cmauid"] not in wp:
            bad_place.append((r["name"], inst[iid]["display_name"], sorted(wp)))
        if wp != wr:
            raw_vs_proc += 1
        if iid in umb:
            queried_umb.append((r["name"], iid))
    owns = [own(inst[i]) for i in q]
    mx, sm = max(owns), sum(owns)
    w, t = r["distinct_works_2021_2025"], r["distinct_top10pct_works_2021_2025"]
    if not (w <= sm) or w < 0.8 * mx or t > w:
        bounds.append((r["name"], w, t, mx, sm))
print("queried ids not inside their CMA (processed layer):", len(bad_place), bad_place[:5])
print("queried ids whose CMA differs raw vs processed layer:", raw_vs_proc)
print("excluded umbrellas that were still queried:", queried_umb)
print("rows violating max-own*0.8 <= distinct <= sum-own or top10 > works:", bounds)

# known umbrella / HQ records
for nm in ("Gouvernement du Québec", "Ministère de la Santé et des Services Sociaux (Québec)", "Université du Québec",
           "Government of Canada", "Natural Resources Canada", "National Research Council Canada",
           "Agriculture and Agri-Food Canada", "Health Canada", "Public Health Agency of Canada", "Statistics Canada",
           "Canadian Space Agency", "Ministry of Health"):
    hits = [k for k, v in inst.items() if v["display_name"] == nm]
    for k in hits:
        queried_in = [r["name"] for r in rows if k in r["queried_ids"]]
        print(f"  {nm}: own 2021-25={own(inst[k]):,}; excluded={'yes' if k in umb else 'NO'}; queried in={queried_in}; geo={(inst[k].get('geo') or {}).get('city')}")

# coverage of the 152 CMA/CAs
have = {r["cmauid"] for r in rows}
missing = sorted((v[0], u) for u, v in pop.items() if u not in have)
print(f"\nCMA/CAs with a row: {len(have)} of {len(pop)}; missing CMAs (type CMA): {[m for m in missing if '(CMA)' in m[0]]}")
print(f"missing CAs: {len(missing)}; e.g. {missing[:8]}")
lbl = [(r['cmauid'], r['name']) for r in rows if 'part' in r['name'].lower()]
print("rows labelled with a provincial 'part' name:", lbl)

# per-100k
by = {r["cmauid"]: r for r in rows}
print("\nregion | distinct works | top10 | top10 share | works/100k | top10/100k | coverage% | institutions (queried)")
for nm, u in REGIONS + [("Saguenay", "408"), ("Québec", "421")]:
    r = by.get(u)
    p = pop[u][1]
    if not r:
        print(nm, "NO ROW"); continue
    w, t = r["distinct_works_2021_2025"], r["distinct_top10pct_works_2021_2025"]
    print(f"{nm} | {w:,} | {t:,} | {t/w*100:.1f}% | {w/p*1e5:,.0f} | {t/p*1e5:,.0f} | {r['coverage_pct']} | {r['institutions']} ({r['institutions_queried']})")
rk = sorted(((r["distinct_works_2021_2025"] / pop[r["cmauid"]][1] * 1e5, pop[r["cmauid"]][0], r["distinct_works_2021_2025"]) for r in rows), reverse=True)
print("\nTop 10 by distinct works per 100k:")
for x in rk[:10]:
    print(f"  {x[1]}: {x[0]:,.0f} (works {x[2]:,})")

# dominance by one non-education institution
print("\nCMAs where one non-education institution's own output > 50% of distinct works:")
for r in rows:
    for iid in r["queried_ids"]:
        i = inst[iid]
        if i.get("type") != "education" and own(i) > 0.5 * r["distinct_works_2021_2025"] and r["distinct_works_2021_2025"] >= 50:
            print(f"  {r['name']}: {i['display_name']} ({i.get('type')}) own {own(i):,} vs distinct {r['distinct_works_2021_2025']:,}; geo city {(i.get('geo') or {}).get('city')}")

# umbrella false positives: federal science bodies whose excluded own works are large
lost = sum(v["own_works_2021_2025"] for v in umb.values() if v["geocoded_cmauid"] == "505")
print(f"\nOwn works of umbrellas excluded from Ottawa-Gatineau: {lost:,} (vs Ottawa-Gatineau distinct {by['505']['distinct_works_2021_2025']:,})")
lostq = {u: sum(v["own_works_2021_2025"] for v in umb.values() if v["geocoded_cmauid"] == u) for u in {v["geocoded_cmauid"] for v in umb.values()}}
print("Excluded own works by geocoded CMA:", {k: v for k, v in sorted(lostq.items(), key=lambda kv: -kv[1])[:8]})
