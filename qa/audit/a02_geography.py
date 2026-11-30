"""Independent geography checks: counts, cross-table key agreement, canary cities via ER + FSA layers,
and border gap/overlap tests for cross-provincial CMA/CAs (Ottawa-Gatineau, Lloydminster, Hawkesbury, Campbellton)."""
import csv, io, json, os, zipfile, collections
from shapely.geometry import shape, Point
from shapely.strtree import STRtree
from shapely.ops import unary_union
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
B = os.path.join(ROOT, "data", "raw", "boundaries")
S = os.path.join(ROOT, "data", "raw", "statcan")

def feats(n):
    return json.load(open(os.path.join(B, f"{n}_2021.geojson"), encoding="utf-8"))["features"]

def rows(pid):
    z = zipfile.ZipFile(os.path.join(S, f"{pid}-eng.zip"))
    return csv.DictReader(io.TextIOWrapper(z.open(f"{pid}.csv"), encoding="utf-8-sig"))

L = {n: feats(n) for n in ("pr", "er", "cd", "cma_ca", "fsa")}
print("PR unique PRUID:", len({f["properties"]["PRUID"] for f in L["pr"]}))
print("ER unique ERUID:", len({f["properties"]["ERUID"] for f in L["er"]}), " ER PRUIDs:", len({f["properties"]["PRUID"] for f in L["er"]}))
print("CD unique CDUID:", len({f["properties"]["CDUID"] for f in L["cd"]}))
# CD must nest in ER? CD->PR prefix consistency
bad = [f["properties"]["CDUID"] for f in L["cd"] if f["properties"]["CDUID"][:2] != f["properties"]["PRUID"]]
print("CDUID prefix != PRUID:", bad)
cma = collections.defaultdict(set)
for f in L["cma_ca"]:
    cma[f["properties"]["CMAUID"]].add(f["properties"]["CMATYPE"])
t = collections.Counter(next(iter(v)) for v in cma.values())
print("CMA/CA unique UID by type:", dict(t), " CMAs(B)=", t["B"], " CAs(D+K)=", t["D"] + t["K"], " features=", len(L["cma_ca"]))
geo_uids = set(cma)

# Cross-table keys: 17-10-0148-01 (2025), 33-10-1176-01, 36-10-0468-01
pop_uids = {}
for r in rows("17100148"):
    if r["REF_DATE"] == "2025" and r["Gender"] == "Total - gender" and r["Age group"] == "All ages" and r["DGUID"][4:9] in ("S0503", "S0504"):
        pop_uids[r["DGUID"][9:]] = r["GEO"]
print("17-10-0148-01 CMA/CA UIDs:", len(pop_uids), " not in boundaries:", set(pop_uids) - geo_uids, " boundaries not in pop:", geo_uids - set(pop_uids))
bc = {r["DGUID"][9:] for r in rows("33101176") if r["DGUID"][4:9] == "S0503" and r["Employment size"] == "Total, with employees" and r["North American Industry Classification System (NAICS)"] == "Total, all industries [1]"}
cma_b = {u for u, v in cma.items() if "B" in v}
print("33-10-1176-01 CMA UIDs:", len(bc), " == boundary CMAs:", bc == cma_b)
gdp_codes = set()
for r in rows("36100468"):
    if r["REF_DATE"] == "2022" and "S050" in r["DGUID"]:
        gdp_codes.add(r["DGUID"][-3:])
print("36-10-0468-01 2022 CMA codes:", len(gdp_codes), " == boundary CMAs:", gdp_codes == cma_b, " diff:", gdp_codes ^ cma_b)

# Canary cities via other layers
G = json.load(open(os.path.join(ROOT, "pipeline", "verify", "golden_benchmarks.json"), encoding="utf-8"))
def index(n):
    gs = [shape(f["geometry"]) for f in L[n]]
    return STRtree(gs), gs, [f["properties"] for f in L[n]]
IDX = {n: index(n) for n in ("er", "fsa", "cma_ca", "pr")}
def hit(n, pt):
    tree, gs, ps = IDX[n]
    return [ps[i] for i in tree.query(pt) if gs[i].covers(pt)]
FSA_LETTER = {"10": "A", "11": "C", "12": "B", "13": "E", "24": "GHJ", "35": "KLMNP", "46": "R", "47": "S", "48": "T", "59": "V", "60": "Y", "61": "X", "62": "X"}
print("\nCanary cities (ER layer PRUID, FSA layer letter, FSA representative point -> CMA/CA):")
for c in G["canary_cities"]:
    pt = Point(c["lon"], c["lat"])
    er = hit("er", pt); fsa = hit("fsa", pt)
    fs = fsa[0]["CFSAUID"] if fsa else None
    # representative point of the FSA polygon -> CMA
    rp_cma = None
    if fsa:
        tree, gs, ps = IDX["fsa"]
        g = [gs[i] for i in tree.query(pt) if gs[i].covers(pt)][0]
        rp_cma = [p["CMANAME"] for p in hit("cma_ca", g.representative_point())]
    ok_pr = bool(er) and er[0]["PRUID"] == c["pruid"]
    ok_fsa = bool(fs) and fs[0] in FSA_LETTER[c["pruid"]]
    print(f"  {c['name']:30s} ER={er[0]['ERNAME'] if er else None!s:35s} ER.PRUID ok={ok_pr}  FSA={fs} letter ok={ok_fsa}  FSA-rep-pt CMA={rp_cma}")

# Border gaps / overlaps for cross-border CMA/CAs (PR polygons clipped to the CMA bbox, prepared)
from shapely.geometry import box
from shapely.prepared import prep
from shapely.validation import make_valid, explain_validity
for n in ('pr','er','cd','cma_ca','fsa'):
    gs = IDX[n][1] if n in IDX else [shape(f['geometry']) for f in L[n]]
    bad = [(L[n][k]['properties'].get('PRUID'), explain_validity(g)[:60]) for k, g in enumerate(gs) if not g.is_valid]
    print(f'invalid geometries in {n}: {len(bad)} of {len(gs)}', bad[:5])

print("\nBorder tests (grid ~0.005 deg inside each cross-border CMA/CA union, plus 2 km buffer):")
pr_tree, pr_g, pr_p = IDX["pr"]
for uid in ("505", "840", "502", "330"):
    parts = [(make_valid(shape(f["geometry"])), f["properties"]) for f in L["cma_ca"] if f["properties"]["CMAUID"] == uid]
    u = unary_union([g for g, _ in parts]).buffer(0.02)
    bb = box(*u.bounds)
    clip = [(pr_p[i]["PRUID"], prep(make_valid(pr_g[i]).intersection(bb)), make_valid(pr_g[i]).intersection(bb)) for i in pr_tree.query(bb)]
    pov = 0.0
    for a in range(len(clip)):
        for b in range(a + 1, len(clip)):
            pov += clip[a][2].intersection(clip[b][2]).area
    ov = parts[0][0].intersection(parts[1][0]).area
    pparts = [(prep(g), pp["PRUID"]) for g, pp in parts]
    up = prep(unary_union([g for g, _ in parts]))
    minx, miny, maxx, maxy = u.bounds
    n0 = n2 = mism = tot = 0
    for x in np.arange(minx, maxx, 0.005):
        for y in np.arange(miny, maxy, 0.005):
            p = Point(x, y)
            if not up.covers(p):
                continue
            tot += 1
            prs = [c[0] for c in clip if c[1].covers(p)]
            part = [pr for g, pr in pparts if g.covers(p)]
            if not prs: n0 += 1
            elif len(prs) > 1: n2 += 1
            if prs and part and prs[0] not in part: mism += 1
    print(f"  {uid} {parts[0][1]['CMANAME'][:34]}: CMA part-part overlap={ov:.2e} deg2; PR-PR overlap in bbox={pov:.2e} deg2; "
          f"grid pts={tot}; in no PR={n0}; in 2 PR={n2}; PR != part PRUID={mism}")

# Saskatoon / Yellowknife FSA follow-up: nearest FSA and whether FSA layer is water-clipped
from shapely.ops import nearest_points
for nm in ("Saskatoon", "Yellowknife"):
    c = [c for c in G["canary_cities"] if c["name"] == nm][0]
    pt = Point(c["lon"], c["lat"])
    tree, gs, ps = IDX["fsa"]
    j = tree.nearest(pt)
    print(f"{nm}: nearest FSA {ps[j]['CFSAUID']} at {gs[j].distance(pt)*111:.2f} km (deg*111); rep-point CMA {[p['CMANAME'] for p in hit('cma_ca', gs[j].representative_point())]}")
    # share of FSA area in CA
    tc, gc, pc = IDX["cma_ca"]
    for k in tc.query(gs[j]):
        a = make_valid(gs[j]).intersection(make_valid(gc[k])).area / gs[j].area
        if a > 0: print(f"    {ps[j]['CFSAUID']} area share in {pc[k]['CMANAME']}: {a*100:.1f}%")
