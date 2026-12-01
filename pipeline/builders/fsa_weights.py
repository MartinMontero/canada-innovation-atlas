"""SPEC F10: population-weighted postal area (FSA) -> CMA/CA and ER shares (no network).

A postal code is known only to its FSA (first three characters), and an FSA can straddle a city edge:
Yellowknife's X1A is 273,151 km² of which 0.05% lies in the CA, yet most of its people live there. So
each FSA is split by where its people live, not by area:

  1. 2021 population of every dissemination area (DA): 98-10-0015-01 (WDS).
  2. Representative point of every dissemination block (DB) in that DA: StatCan ArcGIS layer 13
     (pipeline.sources.population_points). DB populations are not open, so a DA's population is split
     equally among its blocks; a DA is 400-700 people, so this only matters for the few DAs that straddle
     an FSA line.
  3. Each block point is placed in its FSA, CMA/CA and ER polygon (data/processed/boundaries, F9).

Output data/processed/fsa/fsa_weights.json:
  {fsa: {"pop": n, "cma": {cmauid: share}, "er": {eruid: share}, "outside_cma": share}}
plus fsa_audit.json comparing each FSA's total with 98-10-0019-01 (FSA populations).

Usage:  .venv\\Scripts\\python -m pipeline.builders.fsa_weights
"""
import csv
import io
import json
import os
import sys
import zipfile
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RAW = os.path.join(ROOT, "data", "raw")
BND = os.path.join(ROOT, "data", "processed", "boundaries")
OUT = os.path.join(ROOT, "data", "processed", "fsa")
PROVINCES = ["10", "11", "12", "13", "24", "35", "46", "47", "48", "59", "60", "61", "62"]


def census(pid8, level, column):
    z = zipfile.ZipFile(os.path.join(RAW, "statcan", f"{pid8}-eng.zip"))
    name = [n for n in z.namelist() if not n.endswith("MetaData.csv")][0]
    out = {}
    for r in csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig")):
        if r["DGUID"][4:9] == level and r[column] not in ("", None):
            out[r["DGUID"][9:]] = float(r[column])
    return out


def da_population():
    return census("98100015", "S0512", "Population and dwelling counts (5): Population, 2021 [1]")


def fsa_population():
    return census("98100019", "A0011", "Population and dwelling counts (3):Population, 2021[1]")


def locator(name, key):
    from shapely.geometry import shape
    from shapely.strtree import STRtree
    feats = json.load(open(os.path.join(BND, name), encoding="utf-8"))["features"]
    geoms = [shape(f["geometry"]) for f in feats]
    tree = STRtree(geoms)
    ids = [f["properties"][key] for f in feats]

    def find(pt):
        hits = sorted({ids[k] for k in tree.query(pt) if geoms[k].covers(pt)})
        return hits[0] if hits else None
    return find


def block_points():
    for pr in PROVINCES:
        path = os.path.join(RAW, "population", f"db_points_{pr}.json")
        if not os.path.exists(path):
            raise FileNotFoundError(f"{path} missing: run python -m pipeline.sources.population_points")
        yield from json.load(open(path, encoding="utf-8"))["blocks"]


def build():
    from pyproj import Transformer
    from shapely.geometry import Point
    to_ll = Transformer.from_crs("EPSG:3347", "EPSG:4326", always_xy=True)
    da_pop = da_population()
    blocks = defaultdict(list)
    for dbuid, x, y in block_points():
        blocks[dbuid[:8]].append((x, y))
    fsa_of, cma_of, er_of = (locator("fsa_2021.geojson", "CFSAUID"), locator("cma_ca_2021.geojson", "CMAUID"),
                             locator("er_2021.geojson", "ERUID"))
    acc = defaultdict(lambda: {"pop": 0.0, "cma": defaultdict(float), "er": defaultdict(float), "outside_cma": 0.0})
    no_blocks, no_fsa = 0.0, 0.0
    for dauid, pop in da_pop.items():
        pts = blocks.get(dauid)
        if not pts:
            no_blocks += pop
            continue
        share = pop / len(pts)
        for x, y in pts:
            lon, lat = to_ll.transform(x, y)
            pt = Point(lon, lat)
            fsa = fsa_of(pt)
            if fsa is None:
                no_fsa += share
                continue
            a = acc[fsa]
            a["pop"] += share
            cma = cma_of(pt)
            if cma:
                a["cma"][cma] += share
            else:
                a["outside_cma"] += share
            er = er_of(pt)
            if er:
                a["er"][er] += share
    weights = {}
    for fsa, a in sorted(acc.items()):
        p = a["pop"]
        if p <= 0:
            continue
        weights[fsa] = {"pop": round(p), "cma": {k: round(v / p, 5) for k, v in sorted(a["cma"].items())},
                        "er": {k: round(v / p, 5) for k, v in sorted(a["er"].items())},
                        "outside_cma": round(a["outside_cma"] / p, 5)}
    official = fsa_population()
    diffs = sorted(((abs(weights.get(f, {}).get("pop", 0) - v), f, v, weights.get(f, {}).get("pop", 0))
                    for f, v in official.items()), reverse=True)
    audit = {"da_population": round(sum(da_pop.values())), "placed": round(sum(a["pop"] for a in acc.values())),
             "da_without_blocks": round(no_blocks), "blocks_outside_every_fsa": round(no_fsa),
             "fsas": len(weights), "fsas_official": len(official),
             "largest_differences_vs_98_10_0019": [{"fsa": f, "official": v, "weighted": w} for _, f, v, w in diffs[:20]],
             "X1A": weights.get("X1A")}
    return weights, audit


def main() -> int:
    weights, audit = build()
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "fsa_weights.json"), "w", encoding="utf-8") as f:
        json.dump(weights, f, separators=(",", ":"))
    with open(os.path.join(OUT, "fsa_audit.json"), "w", encoding="utf-8") as f:
        json.dump(audit, f, indent=1)
    print(json.dumps({k: v for k, v in audit.items() if k != "largest_differences_vs_98_10_0019"}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
