"""Round 2 (fast subset of b02): processed-layer validity, counts/properties vs raw, provenance hash,
Saskatoon/S7L, Yellowknife/X1A (rep point and area share), cross-border part overlaps, CMA/CA pairwise overlaps,
and CMA/CA total area vs raw (buffer(0)) in ESRI:102001."""
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import shapely  # noqa: E402
from pyproj import Transformer  # noqa: E402
from shapely.geometry import Point, shape  # noqa: E402
from shapely.strtree import STRtree  # noqa: E402
from common import RAW, ROOT  # noqa: E402

_tr = Transformer.from_crs("EPSG:4326", "ESRI:102001", always_xy=True)
def km2(g):
    return shapely.transform(g, lambda xy: np.column_stack(_tr.transform(xy[:, 0], xy[:, 1]))).area / 1e6

PROC = os.path.join(ROOT, "data", "processed", "boundaries")
KEY = {"pr_2021": "PRUID", "er_2021": "ERUID", "cd_2021": "CDUID", "cma_ca_2021": "CMAPUID", "fsa_2021": "CFSAUID"}
P = {}
for name, key in KEY.items():
    rb = open(os.path.join(RAW, "boundaries", f"{name}.geojson"), "rb").read()
    raw = json.loads(rb)["features"]
    pj = json.load(open(os.path.join(PROC, f"{name}.geojson"), encoding="utf-8"))
    pf = pj["features"]
    gs = [shape(f["geometry"]) for f in pf]
    P[name] = (pf, gs)
    print(f"{name}: raw {len(raw)} / processed {len(pf)}; same key set={ {f['properties'][key] for f in raw} == {f['properties'][key] for f in pf} }; "
          f"properties identical (in order)={[f['properties'] for f in raw] == [f['properties'] for f in pf]}; "
          f"invalid={sum(1 for g in gs if not g.is_valid)}; empty={sum(1 for g in gs if g.is_empty)}; "
          f"types={sorted({g.geom_type for g in gs})}; provenance hash ok={pj['provenance']['raw_sha256'] == hashlib.sha256(rb).hexdigest()}; "
          f"repaired={pj['provenance'].get('features_repaired')}", flush=True)
    if name == "cma_ca_2021":
        ch = []
        for f, g in zip(raw, gs):
            a0 = km2(shape(f["geometry"]).buffer(0)); a1 = km2(g)
            ch.append((abs(a1 - a0) / a0 * 100, f["properties"]["CMANAME"][:30], round(a0, 2), round(a1, 2), round(f["properties"]["LANDAREA"], 2)))
        ch.sort(reverse=True)
        print("  CMA/CA area change vs raw.buffer(0), top 4 (%, name, raw km2, processed km2, LANDAREA attr):", ch[:4], flush=True)

def tree(name):
    pf, gs = P[name]
    return STRtree(gs), gs, [f["properties"] for f in pf]
T = {n: tree(n) for n in ("fsa_2021", "cma_ca_2021")}
def hit(n, lon, lat):
    t, g, p = T[n]; pt = Point(lon, lat)
    return [p[j] for j in t.query(pt) if g[j].covers(pt)]

print("Saskatoon (52.1332,-106.67): FSA", [p["CFSAUID"] for p in hit("fsa_2021", -106.67, 52.1332)], "CMA", [p["CMANAME"] for p in hit("cma_ca_2021", -106.67, 52.1332)])
print("Yellowknife (62.454,-114.3718): FSA", [p["CFSAUID"] for p in hit("fsa_2021", -114.3718, 62.454)], "CA", [p["CMANAME"] for p in hit("cma_ca_2021", -114.3718, 62.454)])
t, g, p = T["fsa_2021"]
x1a = [g[j] for j in range(len(p)) if p[j]["CFSAUID"] == "X1A"][0]
rp = x1a.representative_point()
tc, gc, pc = T["cma_ca_2021"]
shares = {pc[j]["CMANAME"]: round(km2(x1a.intersection(gc[j])) / km2(x1a) * 100, 2) for j in tc.query(x1a) if x1a.intersection(gc[j]).area > 0}
print(f"X1A: {km2(x1a):,.0f} km2; rep point -> {[q['CMANAME'] for q in hit('cma_ca_2021', rp.x, rp.y)]}; area share in CA (%): {shares}")
for uid in ("505", "502", "330", "840"):
    parts = [gc[j] for j in range(len(pc)) if pc[j]["CMAUID"] == uid]
    print(f"CMA {uid}: part-part overlap after repair {km2(parts[0].intersection(parts[1])):.3f} km2")
ovs = []
for j in range(len(gc)):
    for k in tc.query(gc[j]):
        if k > j and pc[j]["CMAUID"] != pc[k]["CMAUID"]:
            a = km2(gc[j].intersection(gc[k]))
            if a > 0.001:
                ovs.append((pc[j]["CMANAME"][:25], pc[k]["CMANAME"][:25], round(a, 3)))
print("pairwise overlaps between different CMA/CAs (>0.001 km2):", ovs)
