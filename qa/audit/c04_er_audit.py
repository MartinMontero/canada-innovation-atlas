"""c04: N2 audit - ER assignment, ERs without data, dominance, province consistency. No network."""
import json, os, sys, collections, math
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
from shapely.geometry import Point, shape
from pipeline.sources import openalex_cma as oc
from pipeline.sources.science_grants import works_2021_2025 as w

inst = json.load(open(os.path.join(ROOT, "data/raw/openalex/institutions_ca.json"), encoding="utf-8"))
by_id = {oc.short(i): i for i in inst}
cma, names = oc.assign_cmas(inst)
er, er_names = oc.assign_ers(inst)
E = json.load(open(os.path.join(ROOT, "data/raw/openalex/er_distinct_works_2021_2025.json"), encoding="utf-8"))
excl = set(E["government_excluded"]) | set(E["umbrellas_excluded"])
feats = json.load(open(os.path.join(ROOT, "data/processed/boundaries/er_2021.geojson"), encoding="utf-8"))["features"]
geom = {f["properties"]["ERUID"]: shape(f["geometry"]) for f in feats}
rawf = json.load(open(os.path.join(ROOT, "data/raw/boundaries/er_2021.geojson"), encoding="utf-8"))["features"] if os.path.exists(os.path.join(ROOT, "data/raw/boundaries/er_2021.geojson")) else None

PROV = {"10": "Newfoundland and Labrador", "11": "Prince Edward Island", "12": "Nova Scotia", "13": "New Brunswick",
        "24": "Quebec", "35": "Ontario", "46": "Manitoba", "47": "Saskatchewan", "48": "Alberta", "59": "British Columbia",
        "60": "Yukon", "61": "Northwest Territories", "62": "Nunavut"}

# 1. Independent check: brute-force contains on every ER polygon (no STRtree), multi-hits, province consistency
multi, mism, nogeo, outside = 0, [], 0, []
for k, i in by_id.items():
    g = i.get("geo") or {}
    if g.get("latitude") is None:
        nogeo += 1; continue
    pt = Point(g["longitude"], g["latitude"])
    hits = [u for u, gm in geom.items() if gm.covers(pt)]
    if len(hits) > 1: multi += 1
    if (hits[0] if hits else None) != er[k]:
        mism.append(k)
    if not hits:
        outside.append(k)
    elif g.get("region") and PROV[hits[0][:2]] != g.get("region") and w(i) > 0:
        print(f"  province mismatch: {k} {i['display_name'][:50]} geo.region={g.get('region')} ER={er_names[hits[0]]['name']} works={w(i)}")
print(f"institutions={len(by_id)} no-geocode={nogeo} brute-force vs pipeline mismatches={len(mism)} multi-hit={multi}")
print(f"geocoded but in no ER polygon: {len(outside)}, works={sum(w(by_id[k]) for k in outside)}")
for k in sorted(outside, key=lambda k: -w(by_id[k]))[:15]:
    g = by_id[k]["geo"]; pt = Point(g["longitude"], g["latitude"])
    near = min(geom, key=lambda u: geom[u].distance(pt))
    print(f"    {k:12s} {w(by_id[k]):5d} {by_id[k]['display_name'][:50]:50s} {g.get('city')} ({g['latitude']:.3f},{g['longitude']:.3f}) nearest ER {er_names[near]['name']} d={geom[near].distance(pt):.3f} deg")
print("no-geocode institutions with works:", sum(1 for k, i in by_id.items() if not (i.get('geo') or {}).get('latitude') and w(i) > 0),
      "works:", sum(w(i) for k, i in by_id.items() if not (i.get('geo') or {}).get('latitude')))

# 2. Spot-check 10+ known institutions
CHECK = {"I185261750": "Toronto", "I141945490": "Lower Mainland--Southwest", "I5023651": "Montréal",
         "I129902397": "Halifax", "I130438778": "Avalon Peninsula", "I32625721": "Saskatoon--Biggar",
         "I43406934": "Capitale-Nationale", "I12093191": "Calgary", "I154425047": "Edmonton",
         "I149244909": "Kingston--Pembroke"}
print("\nSpot checks (expected ER by Statistics Canada 2021 ER definitions):")
names_of = {u: v["name"] for u, v in er_names.items()}
for k, exp in CHECK.items():
    if k not in by_id:
        print("  missing", k); continue
    got = names_of.get(er[k])
    print(f"  {by_id[k]['display_name'][:45]:45s} {by_id[k]['geo'].get('city'):15s} -> {got}  {'OK' if got and exp.split('--')[0].lower() in got.lower() else 'CHECK'}")
for q in ["University of Northern British Columbia", "Lakehead University", "University of Prince Edward Island",
          "Yukon University", "Université du Québec à Rimouski", "Université de Moncton", "Memorial University of Newfoundland",
          "Laurentian University", "Trent University", "University of Lethbridge", "Maurice Lamontagne Institute",
          "Canadian Nuclear Laboratories", "Royal Tyrrell Museum", "Bamfield Marine Sciences Centre", "Aurora College",
          "Nunavut Arctic College", "Université du Québec en Abitibi-Témiscamingue", "Cape Breton University",
          "St. Francis Xavier University", "Acadia University", "Mount Allison University", "Brandon University"]:
    ks = [k for k, i in by_id.items() if i["display_name"] == q]
    for k in ks:
        print(f"  {q[:45]:45s} {by_id[k]['geo'].get('city') or '':15s} -> {names_of.get(er[k])} (CMA/CA {names[cma[k]]['name'] if cma[k] else None}) works={w(by_id[k])} {'EXCL' if k in excl else ''}")

# 3. ERs without data
have = {r["eruid"] for r in E["ers"]}
print("\nERs without a row:")
for u in sorted(set(er_names) - have):
    inside = [k for k in by_id if er[k] == u]
    pt_near = []
    for k, i in by_id.items():
        g = i.get("geo") or {}
        if g.get("latitude") is None: continue
        d = geom[u].distance(Point(g["longitude"], g["latitude"]))
        if 0 < d < 0.2: pt_near.append((round(d, 3), k, i["display_name"], w(i)))
    print(f"  {u} {er_names[u]['name']}: institutions inside={len(inside)} "
          f"{[(by_id[k]['display_name'], w(by_id[k]), 'EXCL' if k in excl else '') for k in inside]}; within 0.2 deg outside: {sorted(pt_near)[:5]}")

# 4. Dominance
print("\nER dominance: largest member's own works / total member own works, and excluded works geocoded in the ER")
Mer = {r["id"]: r for r in json.load(open(os.path.join(ROOT, "data/processed/metrics/er.json"), encoding="utf-8"))}
rows = []
for r in E["ers"]:
    mem = [k for k in by_id if er[k] == r["eruid"] and k not in excl and w(by_id[k]) > 0]
    tot = sum(w(by_id[k]) for k in mem)
    top = max(mem, key=lambda k: w(by_id[k]))
    ex = sum(w(by_id[k]) for k in by_id if er[k] == r["eruid"] and k in excl)
    m = Mer[r["eruid"]]["metrics"]
    rows.append((w(by_id[top]) / tot, r, top, tot, ex, m["science_works_per_100k"]["value"]))
pk = sorted([x for x in rows], key=lambda x: -(x[5] or 0))
rank = {x[1]["eruid"]: i + 1 for i, x in enumerate(pk)}
for share, r, top, tot, ex, p in sorted(rows, key=lambda x: -x[0]):
    if share >= 0.6:
        print(f"  {r['name'][:38]:38s} rank/100k={rank[r['eruid']]:2d} per100k={p:8.1f} D={r['distinct_works_2021_2025']:6d} inst={r['institutions']:3d} "
              f"top={by_id[top]['display_name'][:45]} ({share:.0%}) excl_geocoded={ex}")
print("\nTop 15 ERs by works per 100k:")
for x in pk[:15]:
    print(f"  {rank[x[1]['eruid']]:2d} {x[1]['name'][:40]:40s} {x[5]:8.1f}  top member {by_id[x[2]]['display_name'][:45]} ({x[0]:.0%})")
print("\nExcluded (gov+umbrella) own works by ER:")
c = collections.Counter()
for k in excl:
    c[er[k]] += w(by_id[k])
for u, v in c.most_common(15):
    print(f"  {er_names[u]['name'] if u else None}: {v}")
