"""d03 - Independent reproduction of F10 (fsa_weights.json) from the raw GAF CSV and the DB .dbf.

Does not import pipeline.builders.fsa_weights. Point-in-polygon is brute force: for every polygon, a numpy
bounding-box mask over all block points, then shapely.intersects_xy on the candidates (no STRtree). A
pure-python ray-casting test re-checks a random sample of 2,000 blocks, independent of shapely.

Checks
  1. dbf parse (own reader), GAF parse (csv module, latin-1), block totals vs 98-10-0015-01 (total and per DA)
  2. suppressed (blank) block populations: excluded, not zeroed; are their DAs blank in 98-10-0015-01 too?
  3. CRS: pyproj EPSG:3347 -> 4326 (always_xy) of DARPLAMX/Y vs the GAF's own DARPLAT/DARPLONG
  4. full recomputation of FSA -> CMA/ER shares; compare every FSA with fsa_weights.json
  5. CMA/ER placement by point-in-polygon vs the block's own CMAUID / ERUID in the GAF (authoritative)
  6. sample of 2,000 blocks re-tested with ray casting; every block in straddling FSAs incl. X1A
  7. largest differences vs 98-10-0019-01 and their effect on CMA attribution
"""
import csv
import io
import json
import os
import random
import struct
import sys
import zipfile
from collections import defaultdict

import numpy as np
import shapely
from pyproj import Transformer
from shapely.geometry import shape

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
POP = os.path.join(ROOT, "data", "raw", "population")
BND = os.path.join(ROOT, "data", "processed", "boundaries")
out_lines = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    out_lines.append(s)


# ---------------------------------------------------------------- 1. dbf
def read_dbf():
    with zipfile.ZipFile(os.path.join(POP, "ldb_000b21a_e.zip")) as z:
        names = z.namelist()
        dbf = [n for n in names if n.lower().endswith(".dbf")][0]
        prj = [n for n in names if n.lower().endswith(".prj")]
        prj_txt = z.read(prj[0]).decode("ascii", "replace") if prj else None
        data = z.read(dbf)
    nrec, hlen, rlen = struct.unpack("<IHH", data[4:12])
    fields, off = [], 1
    i = 32
    while data[i] != 0x0D:
        name = data[i:i + 11].split(b"\0")[0].decode()
        ftype = chr(data[i + 11]); size = data[i + 16]; dec = data[i + 17]
        fields.append((name, ftype, off, size, dec)); off += size; i += 32
    assert off == rlen, (off, rlen)
    f = {n: (o, s) for n, _, o, s, _ in fields}
    pts, deleted = {}, 0
    for k in range(nrec):
        rec = data[hlen + k * rlen: hlen + (k + 1) * rlen]
        if rec[:1] == b"*":
            deleted += 1
            continue
        g = lambda n: rec[f[n][0]:f[n][0] + f[n][1]].decode("latin-1").strip()
        pts[g("DBUID")] = (float(g("DBRPLAMX")), float(g("DBRPLAMY")))
    return pts, nrec, deleted, [(n, t, s, d) for n, t, _, s, d in fields], prj_txt


pts, nrec, deleted, fields, prj = read_dbf()
say("## 1. Inputs")
say(f"dbf records {nrec}, deleted {deleted}, unique DBUID {len(pts)}")
say("dbf fields:", fields)
say("prj:", (prj or "none")[:160])

blocks = []  # (dbuid, dauid, pop or None, x, y, cmauid, eruid, pruid, da_x, da_y, da_lat, da_lon, ir)
with zipfile.ZipFile(os.path.join(POP, "2021_92-151_X.zip")) as z:
    rd = csv.DictReader(io.TextIOWrapper(z.open("2021_92-151_X.csv"), encoding="latin-1"))
    for r in rd:
        p = r["DBPOP2021_IDPOP2021"].strip()
        blocks.append((r["DBUID_IDIDU"], r["DAUID_ADIDU"], None if p == "" else int(p),
                       r["CMAUID_RMRIDU"].strip(), r["ERUID_REIDU"].strip(), r["PRUID_PRIDU"],
                       float(r["DARPLAMX_ADLAMX"]), float(r["DARPLAMY_ADLAMY"]),
                       float(r["DARPLAT_ADLAT"]), float(r["DARPLONG_ADLONG"]), r["DBIR2021_IDRI2021"]))
say(f"GAF rows {len(blocks)}, unique DBUID {len({b[0] for b in blocks})}")
supp = [b for b in blocks if b[2] is None]
tot = sum(b[2] for b in blocks if b[2] is not None)
say(f"GAF block population total {tot:,}; blank (suppressed) blocks {len(supp)}; zero-pop blocks "
    f"{sum(1 for b in blocks if b[2] == 0):,}")
missing_pt = [b for b in blocks if b[0] not in pts]
say(f"GAF blocks without a dbf point {len(missing_pt)}; population on them "
    f"{sum(b[2] or 0 for b in missing_pt)}; dbf points not in GAF {len(set(pts) - {b[0] for b in blocks})}")


# 98-10-0015-01
def census(pid8, level, colpart):
    z = zipfile.ZipFile(os.path.join(ROOT, "data", "raw", "statcan", f"{pid8}-eng.zip"))
    name = [n for n in z.namelist() if not n.endswith("MetaData.csv")][0]
    out, blank = {}, set()
    rd = csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig"))
    col = [c for c in rd.fieldnames if colpart in c.replace(" ", "")][0]
    for r in rd:
        if r["DGUID"][4:9] == level:
            v = r[col].strip()
            if v == "":
                blank.add(r["DGUID"][9:])
            else:
                out[r["DGUID"][9:]] = int(float(v))
    return out, blank, col


da_off, da_blank, col = census("98100015", "S0512", "Population,2021")
say(f"98-10-0015-01 column used: {col!r}; DAs {len(da_off)} with value, {len(da_blank)} blank; total {sum(da_off.values()):,}")
da_gaf = defaultdict(int)
da_has_blank = set()
for b in blocks:
    if b[2] is None:
        da_has_blank.add(b[1])
    else:
        da_gaf[b[1]] += b[2]
mism = [(d, da_gaf.get(d), v) for d, v in da_off.items() if da_gaf.get(d, 0) != v]
say(f"DA sums GAF vs 98-10-0015-01: {len(mism)} mismatching DAs (of {len(da_off)})", mism[:5])
say(f"DAs containing a blank block: {len(da_has_blank)}; of which blank in 98-10-0015-01: "
    f"{len(da_has_blank & da_blank)}; with a published value: {len(da_has_blank - da_blank)}")
ca_total = sum(da_off.values())
say(f"Total match: {tot == ca_total} ({tot:,} vs {ca_total:,})")

# ---------------------------------------------------------------- 3. CRS
say("\n## 3. CRS")
tr = Transformer.from_crs("EPSG:3347", "EPSG:4326", always_xy=True)
das = {}
for b in blocks:
    das.setdefault(b[1], (b[6], b[7], b[8], b[9]))
dx = np.array([v[0] for v in das.values()]); dy = np.array([v[1] for v in das.values()])
lon, lat = tr.transform(dx, dy)
elat = np.abs(lat - np.array([v[2] for v in das.values()])); elon = np.abs(lon - np.array([v[3] for v in das.values()]))
say(f"DA points: {len(das)}; max |dlat| {elat.max():.2e} deg, max |dlon| {elon.max():.2e} deg (GAF publishes 6 decimals)")
lon_sw, lat_sw = tr.transform(dy[:3], dx[:3])
say(f"axis-swapped sanity (should be nonsense): {list(zip(np.round(lon_sw, 2), np.round(lat_sw, 2)))}")

# ---------------------------------------------------------------- 4/5. full recompute, brute force
say("\n## 4-5. Full recomputation (bbox mask + shapely.intersects_xy, no STRtree)")
placed = [b for b in blocks if b[2] is not None and b[2] > 0]
X = np.empty(len(placed)); Y = np.empty(len(placed))
at_da = 0
for i, b in enumerate(placed):
    xy = pts.get(b[0])
    if xy is None:
        at_da += 1
        xy = (b[6], b[7])
    X[i], Y[i] = xy
LON, LAT = tr.transform(X, Y)
W = np.array([b[2] for b in placed], dtype=float)
say(f"populated blocks {len(placed):,}, at DA point {at_da}")


def assign(name, key):
    feats = json.load(open(os.path.join(BND, name), encoding="utf-8"))["features"]
    hits = [[] for _ in range(len(placed))]
    for f in feats:
        g = shape(f["geometry"])
        x0, y0, x1, y1 = g.bounds
        m = np.nonzero((LON >= x0) & (LON <= x1) & (LAT >= y0) & (LAT <= y1))[0]
        if len(m) == 0:
            continue
        shapely.prepare(g)
        ok = m[shapely.intersects_xy(g, LON[m], LAT[m])]
        for k in ok:
            hits[k].append(f["properties"][key])
    multi = sum(1 for h in hits if len(set(h)) > 1)
    return [min(h) if h else None for h in hits], multi, feats


fsa, fsa_multi, fsa_feats = assign("fsa_2021.geojson", "CFSAUID")
cma, cma_multi, cma_feats = assign("cma_ca_2021.geojson", "CMAUID")
er, er_multi, er_feats = assign("er_2021.geojson", "ERUID")
say(f"multi-hits: fsa {fsa_multi}, cma {cma_multi}, er {er_multi}")
no_fsa = sum(W[i] for i in range(len(placed)) if fsa[i] is None)
no_er = sum(W[i] for i in range(len(placed)) if er[i] is None)
say(f"population outside every FSA polygon {no_fsa:,.0f} ({100 * no_fsa / tot:.3f}%); outside every ER {no_er:,.0f}")

acc = defaultdict(lambda: [0.0, defaultdict(float), defaultdict(float), 0.0])
for i in range(len(placed)):
    if fsa[i] is None:
        continue
    a = acc[fsa[i]]
    a[0] += W[i]
    if cma[i]:
        a[1][cma[i]] += W[i]
    else:
        a[3] += W[i]
    if er[i]:
        a[2][er[i]] += W[i]
mine = {f: {"pop": round(a[0]), "cma": {k: round(v / a[0], 5) for k, v in a[1].items()},
            "er": {k: round(v / a[0], 5) for k, v in a[2].items()}, "outside_cma": round(a[3] / a[0], 5)}
        for f, a in acc.items() if a[0] > 0}
fw = json.load(open(os.path.join(ROOT, "data", "processed", "fsa", "fsa_weights.json"), encoding="utf-8"))
say(f"FSAs: mine {len(mine)}, fsa_weights {len(fw)}, only mine {sorted(set(mine) - set(fw))}, only theirs {sorted(set(fw) - set(mine))}")
maxd, worst, popd = 0.0, None, 0
for f in set(mine) & set(fw):
    a, b = mine[f], fw[f]
    popd = max(popd, abs(a["pop"] - b["pop"]))
    for lvl in ("cma", "er"):
        for k in set(a[lvl]) | set(b[lvl]):
            d = abs(a[lvl].get(k, 0) - b[lvl].get(k, 0))
            if d > maxd:
                maxd, worst = d, (f, lvl, k)
    d = abs(a["outside_cma"] - b["outside_cma"])
    if d > maxd:
        maxd, worst = d, (f, "outside", "")
say(f"all FSAs compared: max share difference {maxd:.6f} at {worst}; max pop difference {popd}")
say(f"placed total mine {sum(m['pop'] for m in mine.values()):,} vs audit 36,946,263")
er_sum = [f for f, v in fw.items() if abs(sum(v["er"].values()) - 1) > 1e-3]
say(f"FSAs whose ER shares do not sum to 1: {len(er_sum)} {er_sum[:10]}")
cma_sum = [f for f, v in fw.items() if abs(sum(v["cma"].values()) + v["outside_cma"] - 1) > 1e-3]
say(f"FSAs whose CMA shares + outside do not sum to 1: {len(cma_sum)}")

# 5. vs GAF's own CMAUID / ERUID
bad_cma = defaultdict(float); bad_er = 0.0
for i, b in enumerate(placed):
    g = b[3] or None
    if (cma[i] or None) != g:
        bad_cma[(g, cma[i])] += W[i]
    if er[i] != b[4]:
        bad_er += W[i]
tot_bad = sum(bad_cma.values())
say(f"CMA by point-in-polygon vs GAF CMAUID: {tot_bad:,.0f} people differ ({100 * tot_bad / W.sum():.3f}%)")
say("  largest (GAF cma -> PIP cma, people):", sorted(bad_cma.items(), key=lambda kv: -kv[1])[:12])
say(f"ER by point-in-polygon vs GAF ERUID: {bad_er:,.0f} people differ ({100 * bad_er / W.sum():.3f}%)")
# per-CMA impact: people attributed vs GAF
cma_pip = defaultdict(float); cma_gaf = defaultdict(float)
for i, b in enumerate(placed):
    if cma[i]:
        cma_pip[cma[i]] += W[i]
    if b[3]:
        cma_gaf[b[3]] += W[i]
rel = sorted(((abs(cma_pip[k] - v) / v, k, v, cma_pip[k]) for k, v in cma_gaf.items()), reverse=True)[:8]
say("  largest relative CMA population error from generalized polygons:",
    [(k, int(v), int(p), f"{100 * r:.2f}%") for r, k, v, p in rel])

# ---------------------------------------------------------------- 6. sample re-test with ray casting
say("\n## 6. Ray-casting re-test (pure python) on 2,000 random blocks + straddling FSAs")


def ring_contains(ring, x, y):
    c = False
    n = len(ring)
    for i in range(n - 1):
        x1, y1 = ring[i]; x2, y2 = ring[i + 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def geom_contains(gj, x, y):
    polys = gj["coordinates"] if gj["type"] == "MultiPolygon" else [gj["coordinates"]]
    for poly in polys:
        if ring_contains(poly[0], x, y) and not any(ring_contains(h, x, y) for h in poly[1:]):
            return True
    return False


fsa_bb = [(f["properties"]["CFSAUID"], shape(f["geometry"]).bounds, f["geometry"]) for f in fsa_feats]
cma_bb = [(f["properties"]["CMAUID"], shape(f["geometry"]).bounds, f["geometry"]) for f in cma_feats]


def rc(bb, x, y):
    return sorted({k for k, (x0, y0, x1, y1), g in bb if x0 <= x <= x1 and y0 <= y <= y1 and geom_contains(g, x, y)})


random.seed(20261203)
sample = random.sample(range(len(placed)), 2000)
dis_f = dis_c = 0
for i in sample:
    a = rc(fsa_bb, LON[i], LAT[i]); c = rc(cma_bb, LON[i], LAT[i])
    dis_f += (a[0] if a else None) != fsa[i]
    dis_c += (c[0] if c else None) != cma[i]
say(f"sample 2,000: FSA disagreements ray-cast vs shapely {dis_f}; CMA disagreements {dis_c}")

straddle = ["X1A", "K0A", "J9J", "L0R", "T4B", "N0B", "S7T", "V0N"]
straddle = [s for s in straddle if s in fw]
for s in straddle:
    idx = [i for i in range(len(placed)) if fsa[i] == s]
    cnt = defaultdict(float); tot_s = 0.0; disagree = 0
    for i in idx:
        c = rc(cma_bb, LON[i], LAT[i])
        c = c[0] if c else None
        disagree += c != cma[i]
        cnt[c or "outside"] += W[i]; tot_s += W[i]
    shares = {k: round(v / tot_s, 5) for k, v in sorted(cnt.items(), key=lambda kv: -kv[1])}
    gaf = defaultdict(float)
    for i in idx:
        gaf[placed[i][3] or "outside"] += W[i]
    gshares = {k: round(v / tot_s, 5) for k, v in sorted(gaf.items(), key=lambda kv: -kv[1])}
    say(f"{s}: blocks {len(idx)}, pop {tot_s:,.0f}; ray-cast CMA shares {shares}; GAF-CMAUID shares {gshares}; "
        f"stored cma {fw[s]['cma']} outside {fw[s]['outside_cma']}; shapely/ray disagreements {disagree}")

# ---------------------------------------------------------------- 7. vs 98-10-0019-01
say("\n## 7. vs 98-10-0019-01")
fsa_off, fsa_blank, col = census("98100019", "A0011", "Population,2021")
say(f"98-10-0019-01 column {col!r}: {len(fsa_off)} FSAs, blank {len(fsa_blank)}; total {sum(fsa_off.values()):,}")
absdiff = sum(abs(mine.get(f, {}).get("pop", 0) - v) for f, v in fsa_off.items())
say(f"sum |weighted - official| over FSAs {absdiff:,.0f} = {100 * absdiff / 2 / tot:.2f}% of people in a different FSA")
say(f"official FSAs absent from weights: {[(f, v) for f, v in fsa_off.items() if f not in fw]}")
big = sorted(((abs(mine.get(f, {}).get("pop", 0) - v), f, v) for f, v in fsa_off.items()), reverse=True)[:12]
for d, f, v in big:
    w = fw.get(f, {})
    say(f"  {f}: official {v:,}, weighted {w.get('pop')}, cma {w.get('cma')}, outside {w.get('outside_cma')}")
# how much of the misallocation crosses a CMA boundary: compare FSA's CMA composition only matters if FSA straddles
cross = [f for f, v in fw.items() if 0.02 < v["outside_cma"] < 0.98 or len(v["cma"]) > 1]
say(f"FSAs that straddle a CMA/CA edge (2-98% split or >1 CMA): {len(cross)} of {len(fw)}")
big_cross = [f for _, f, _ in big if f in cross]
say(f"of the 12 largest differences, straddling: {big_cross}")

with open(os.path.join(os.path.dirname(__file__), "d03_f10_reproduce.out.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(out_lines) + "\n")
