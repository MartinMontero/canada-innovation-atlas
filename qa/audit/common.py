"""Shared helpers for the Phase 2 audit (read-only on data/raw)."""
import csv, io, json, os, zipfile
from shapely.geometry import shape, Point
from shapely.strtree import STRtree

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RAW = os.path.join(ROOT, "data", "raw")

# The 10 audit regions: CMAUID from the 2021 SGC (cma_ca_2021.geojson / DGUIDs)
REGIONS = [("Toronto", "535"), ("Montréal", "462"), ("Vancouver", "933"), ("Kitchener - Cambridge - Waterloo", "541"),
           ("Calgary", "825"), ("Ottawa - Gatineau", "505"), ("Halifax", "205"), ("Saskatoon", "725"),
           ("Greater Sudbury", "580"), ("Whitehorse", "990")]

def statcan(pid):
    z = zipfile.ZipFile(os.path.join(RAW, "statcan", f"{pid}-eng.zip"))
    return csv.DictReader(io.TextIOWrapper(z.open(f"{pid}.csv"), encoding="utf-8-sig"))

def cma_index():
    feats = json.load(open(os.path.join(RAW, "boundaries", "cma_ca_2021.geojson"), encoding="utf-8"))["features"]
    geoms = [shape(f["geometry"]) for f in feats]
    return STRtree(geoms), geoms, [f["properties"] for f in feats]

def locate(idx, lon, lat):
    tree, geoms, props = idx
    p = Point(lon, lat)
    return [props[i] for i in tree.query(p) if geoms[i].covers(p)]

def population(year):
    """{CMAUID: persons} from 17-10-0148-01, exact 'Total - gender' and 'All ages', whole CMA/CA rows only (S0503/S0504)."""
    out = {}
    for r in statcan("17100148"):
        if r["REF_DATE"] == str(year) and r["Gender"] == "Total - gender" and r["Age group"] == "All ages" \
                and r["DGUID"][4:9] in ("S0503", "S0504"):
            out[r["DGUID"][9:]] = (r["GEO"], int(r["VALUE"]) if r["VALUE"] else None, r["STATUS"], r["SYMBOL"])
    return out
