"""Round 2: data/processed/boundaries vs data/raw/boundaries.
Validity, feature/property preservation, provenance hash, area change (equal-area ESRI:102001), part overlaps,
Saskatoon/S7L and Yellowknife/X1A, and FSA->CMA by area share."""
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pyproj import Transformer  # noqa: E402
from shapely.geometry import Point, shape  # noqa: E402
import shapely  # noqa: E402
import numpy as np  # noqa: E402
from shapely.strtree import STRtree  # noqa: E402
from shapely.validation import make_valid  # noqa: E402
from common import RAW, ROOT  # noqa: E402

PROC = os.path.join(ROOT, "data", "processed", "boundaries")
_tr = Transformer.from_crs("EPSG:4326", "ESRI:102001", always_xy=True)


def transform(_unused, g):
    """Vectorized lon/lat -> ESRI:102001 (Canada Albers equal-area)."""
    return shapely.transform(g, lambda xy: np.column_stack(_tr.transform(xy[:, 0], xy[:, 1])))


albers = None
KEY = {"pr_2021": "PRUID", "er_2021": "ERUID", "cd_2021": "CDUID", "cma_ca_2021": "CMAPUID", "fsa_2021": "CFSAUID"}
L = {}
for name, key in KEY.items():
    rb = open(os.path.join(RAW, "boundaries", f"{name}.geojson"), "rb").read()
    raw = json.loads(rb)["features"]
    pj = json.load(open(os.path.join(PROC, f"{name}.geojson"), encoding="utf-8"))
    pf = pj["features"]
    prov = pj.get("provenance", {})
    rmap = {f["properties"][key]: f for f in raw}
    pmap = {f["properties"][key]: f for f in pf}
    props_same = all(rmap[k]["properties"] == pmap[k]["properties"] for k in rmap if k in pmap)
    invalid = sum(1 for f in pf if not shape(f["geometry"]).is_valid)
    types = sorted({f["geometry"]["type"] for f in pf})
    dA = []
    for k, f in rmap.items():
        a0b = transform(albers, shape(f["geometry"]).buffer(0)).area
        a1 = transform(albers, shape(pmap[k]["geometry"])).area
        dA.append((abs(a1 - a0b) / a0b * 100 if a0b else 0, k, a0b / 1e6, a1 / 1e6, 0))
    dA.sort(reverse=True)
    tot0 = sum(x[2] for x in dA); tot1 = sum(x[3] for x in dA)
    print(f"{name}: raw {len(raw)} / processed {len(pf)} features; keys equal={set(rmap)==set(pmap)}; properties identical={props_same}; "
          f"invalid now={invalid}; geom types={types}; provenance sha256 matches raw={prov.get('raw_sha256')==hashlib.sha256(rb).hexdigest()}; "
          f"repaired={prov.get('features_repaired')}")
    print(f"    total area (km2, buffer(0) raw vs processed): {tot0:,.0f} vs {tot1:,.0f} ({(tot1-tot0)/tot0*100:+.4f}%); "
          f"largest per-feature change: {[(k, f'{p:.3f}%', f'{a:,.1f}->{b:,.1f}') for p, k, a, b, _ in dA[:3]]}")
    L[name] = pf

def idx(feats):
    g = [shape(f["geometry"]) for f in feats]
    return STRtree(g), g, [f["properties"] for f in feats]

I = {n: idx(f) for n, f in L.items()}
def hit(n, lon, lat):
    t, g, p = I[n]; pt = Point(lon, lat)
    return [p[j] for j in t.query(pt) if g[j].covers(pt)]

print("\nSaskatoon (52.1332,-106.67) FSA:", [p["CFSAUID"] for p in hit("fsa_2021", -106.67, 52.1332)],
      " CMA:", [p["CMANAME"] for p in hit("cma_ca_2021", -106.67, 52.1332)])
print("Yellowknife (62.454,-114.3718) FSA:", [p["CFSAUID"] for p in hit("fsa_2021", -114.3718, 62.454)],
      " CA:", [p["CMANAME"] for p in hit("cma_ca_2021", -114.3718, 62.454)])
t, g, p = I["fsa_2021"]
x1a = [g[j] for j in range(len(p)) if p[j]["CFSAUID"] == "X1A"][0]
rp = x1a.representative_point()
tc, gc, pc = I["cma_ca_2021"]
share = {pc[j]["CMANAME"]: x1a.intersection(gc[j]).area / x1a.area for j in tc.query(x1a) if x1a.intersection(gc[j]).area > 0}
print(f"X1A: area {transform(albers, x1a).area/1e6:,.0f} km2; rep point in CA: {[q['CMANAME'] for q in hit('cma_ca_2021', rp.x, rp.y)]}; area shares: {share}")

# Cross-border part overlaps in processed CMA layer
for uid in ("505", "502", "330", "840"):
    parts = [shape(f["geometry"]) for f in L["cma_ca_2021"] if f["properties"]["CMAUID"] == uid]
    ov = transform(albers, parts[0].intersection(parts[1])).area / 1e6
    print(f"CMA {uid} part-part overlap after repair: {ov:.3f} km2")

# Points now covered by >1 feature in the same layer (overlaps among neighbours), CMA layer sample: pairwise overlaps
ovs = []
for j in range(len(gc)):
    for k in tc.query(gc[j]):
        if k > j:
            a = transform(albers, gc[j].intersection(gc[k])).area / 1e6
            if a > 0.01:
                ovs.append((pc[j]["CMANAME"][:30], pc[k]["CMANAME"][:30], round(a, 3)))
print("CMA/CA pairwise overlaps > 0.01 km2 in processed layer:", ovs)
