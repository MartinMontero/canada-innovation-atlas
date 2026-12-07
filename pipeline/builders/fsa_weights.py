"""SPEC F10: population-weighted postal area (FSA) -> CMA/CA and ER shares (no network).

A postal code is known only to its FSA (first three characters), and an FSA can straddle a city edge:
Yellowknife's X1A is 273,151 km² of which 0.05% lies in the CA, yet most of its people live there. So
each FSA is split by where its people live, not by area:

  1. 2021 population of every dissemination block (DB): Geographic Attribute File 92-151-X
     (pipeline.sources.census_files, owner-downloaded). Blank counts (incompletely enumerated Indian reserves
     and settlements) stay N/A: they are excluded, as they are from every 2021 census total.
  2. Representative point of every block: the attribute table of the DB cartographic boundary file
     92-163-X2021001 (DBRPLAMX/DBRPLAMY). Blocks that file omits (entirely in coastal waters) use their
     dissemination area's population-weighted point from the GAF.
  3. Each block point is placed in its FSA, CMA/CA and ER polygon (data/processed/boundaries, F9).

  Fallback when those two files are absent: DA populations from 98-10-0015-01 split equally over the block
  points served by StatCan ArcGIS layer 13 (pipeline.sources.population_points).

Output data/processed/fsa/fsa_weights.json:
  {fsa: {"pop": n, "cma": {cmauid: share}, "er": {eruid: share}, "outside_cma": share}}
and, from the same block points, data/processed/fsa/cd_weights.json with the same shape keyed by census
division (CDUID), for sources that place people by census division (OECD REGPAT, pipeline/builders/regpat.py).
plus fsa_audit.json comparing each FSA's total with 98-10-0019-01 (FSA populations).

Usage:  .venv\\Scripts\\python -m pipeline.builders.fsa_weights
"""
import csv
import io
import json
import os
import struct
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


GAF_ZIP = os.path.join(RAW, "population", "2021_92-151_X.zip")
DB_ZIP = os.path.join(RAW, "population", "ldb_000b21a_e.zip")


def gaf_present() -> bool:
    return os.path.exists(GAF_ZIP) and os.path.exists(DB_ZIP)


def arcgis_present() -> bool:
    return all(os.path.exists(os.path.join(RAW, "population", f"db_points_{pr}.json")) for pr in PROVINCES)


def db_representative_points():
    """{DBUID: (x, y)} from the attribute table (.dbf) of the DB cartographic boundary file, EPSG:3347."""
    with zipfile.ZipFile(DB_ZIP) as z, z.open("ldb_000b21a_e.dbf") as fh:
        head = fh.read(32)
        n, header_len, rec_len = struct.unpack("<IHH", head[4:12])
        desc = fh.read(header_len - 32)
        fields, pos = {}, 1  # byte 0 of each record is the deletion flag
        for i in range(0, len(desc) - 1, 32):
            name, size = desc[i:i + 11].split(b"\0")[0].decode("ascii"), desc[i + 16]
            fields[name] = (pos, pos + size)
            pos += size
        (a, b), (xa, xb), (ya, yb) = fields["DBUID"], fields["DBRPLAMX"], fields["DBRPLAMY"]
        out = {}
        for _ in range(n):
            rec = fh.read(rec_len)
            if rec[:1] == b"*":
                continue
            out[rec[a:b].decode("ascii").strip()] = (float(rec[xa:xb]), float(rec[ya:yb]))
    return out


def gaf_blocks(stats):
    """Yield (x, y, population) per populated block; counts blocks by how they were placed in stats."""
    pts = db_representative_points()
    with zipfile.ZipFile(GAF_ZIP) as z, z.open("2021_92-151_X.csv") as raw:
        for r in csv.DictReader(io.TextIOWrapper(raw, encoding="latin-1")):
            pop = r["DBPOP2021_IDPOP2021"].strip()
            if pop == "":
                stats["blocks_suppressed"] += 1  # N/A, never zero (92-151-G, attribute accuracy)
                continue
            pop = float(pop)
            stats["population"] += pop
            if pop <= 0:
                continue
            xy = pts.get(r["DBUID_IDIDU"])
            if xy is None:
                stats["blocks_at_da_point"] += 1
                stats["population_at_da_point"] += pop
                xy = (float(r["DARPLAMX_ADLAMX"]), float(r["DARPLAMY_ADLAMY"]))
            yield xy[0], xy[1], pop


def arcgis_blocks(stats):
    """Fallback: DA populations split equally over ArcGIS block points."""
    da_pop = da_population()
    blocks = defaultdict(list)
    for dbuid, x, y in block_points():
        blocks[dbuid[:8]].append((x, y))
    for dauid, pop in da_pop.items():
        stats["population"] += pop
        pts = blocks.get(dauid)
        if not pts:
            stats["da_without_blocks"] += pop
            continue
        for x, y in pts:
            yield x, y, pop / len(pts)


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
    stats = defaultdict(float)
    if gaf_present():
        source = "92-151-X block populations at 92-163-X2021001 block points"
        blocks = gaf_blocks(stats)
    else:
        source = "98-10-0015-01 DA populations split over ArcGIS layer 13 block points"
        blocks = arcgis_blocks(stats)
    fsa_of, cma_of, er_of, cd_of = (
        locator("fsa_2021.geojson", "CFSAUID"), locator("cma_ca_2021.geojson", "CMAUID"),
        locator("er_2021.geojson", "ERUID"), locator("cd_2021.geojson", "CDUID"))
    new = lambda: {"pop": 0.0, "cma": defaultdict(float), "er": defaultdict(float), "outside_cma": 0.0}
    acc, cd_acc = defaultdict(new), defaultdict(new)
    no_fsa = no_cd = 0.0
    for x, y, share in blocks:
        lon, lat = to_ll.transform(x, y)
        pt = Point(lon, lat)
        cma, er, cd = cma_of(pt), er_of(pt), cd_of(pt)
        if cd is None:
            no_cd += share
        fsa = fsa_of(pt)
        if fsa is None:
            no_fsa += share
        for key, table in ((fsa, acc), (cd, cd_acc)):
            if key is None:
                continue
            a = table[key]
            a["pop"] += share
            if cma:
                a["cma"][cma] += share
            else:
                a["outside_cma"] += share
            if er:
                a["er"][er] += share
    weights, cd_weights = shares(acc), shares(cd_acc)
    official = fsa_population()
    diffs = sorted(((abs(weights.get(f, {}).get("pop", 0) - v), f, v, weights.get(f, {}).get("pop", 0))
                    for f, v in official.items()), reverse=True)
    # "da_population" keeps its name for emit.f10_closed(): it is the 2021 population the source covers.
    audit = {"source": source, "da_population": round(stats["population"]),
             "placed": round(sum(a["pop"] for a in acc.values())),
             "da_without_blocks": round(stats["da_without_blocks"]), "blocks_outside_every_fsa": round(no_fsa),
             "blocks_suppressed": int(stats["blocks_suppressed"]),
             "blocks_at_da_point": int(stats["blocks_at_da_point"]),
             "population_at_da_point": round(stats["population_at_da_point"]),
             "official_population_98_10_0015": round(sum(da_population().values())),
             "fsas": len(weights), "fsas_official": len(official),
             "largest_differences_vs_98_10_0019": [{"fsa": f, "official": v, "weighted": w} for _, f, v, w in diffs[:20]],
             "X1A": weights.get("X1A"), "cds": len(cd_weights), "blocks_outside_every_cd": round(no_cd)}
    return weights, audit, cd_weights


def shares(acc):
    """Population totals to shares: {key: {"pop", "cma": {uid: share}, "er": {uid: share}, "outside_cma"}}."""
    out = {}
    for key, a in sorted(acc.items()):
        p = a["pop"]
        if p <= 0:
            continue
        out[key] = {"pop": round(p), "cma": {k: round(v / p, 5) for k, v in sorted(a["cma"].items())},
                    "er": {k: round(v / p, 5) for k, v in sorted(a["er"].items())},
                    "outside_cma": round(a["outside_cma"] / p, 5)}
    return out


def main() -> int:
    weights, audit, cd_weights = build()
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "fsa_weights.json"), "w", encoding="utf-8") as f:
        json.dump(weights, f, separators=(",", ":"))
    with open(os.path.join(OUT, "cd_weights.json"), "w", encoding="utf-8") as f:
        json.dump(cd_weights, f, separators=(",", ":"))
    with open(os.path.join(OUT, "fsa_audit.json"), "w", encoding="utf-8") as f:
        json.dump(audit, f, indent=1)
    print(json.dumps({k: v for k, v in audit.items() if k != "largest_differences_vs_98_10_0019"}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
