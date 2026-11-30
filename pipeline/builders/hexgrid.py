"""Phase 3: equal-area hex grids (national 20 km base + 10 km corridor insets).

Reads only data/raw/ and data/processed/ (no network).

Geometry
  * CRS: Canada Albers Equal Area Conic (ESRI:102001). EPSG:11899 is not in
    this PROJ database.
  * Pointy-top regular hexagons with flat-to-flat spacing d. Side s = d/sqrt(3),
    area = (sqrt(3)/2) d^2 (346.41 km^2 at 20 km; 86.60 km^2 at 10 km).
    Axial (q, r): x = d (q + r/2), y = 1.5 s r.
  * A hex is land when its centre falls inside a province/territory polygon
    (repaired 2021 cartographic boundaries, which are land-only).
  * Region ids (PRUID, ERUID, CDUID, CMAUID) are taken at the hex centre.
  * Every CMA/CA also gets a "city hex": the land hex nearest its representative
    point, so CAs smaller than one hex still appear.

Terrain
  * NRCan 2020 Land Cover of Canada overview (EPSG:3979), majority of 19 sample
    points per hex, mapped to biomes with BIOMES below. Class codes are from the
    official Class Index (data/raw/nrcan/ClassIndex_v2.pdf).

Usage:  .venv\\Scripts\\python -m pipeline.builders.hexgrid
"""
import json
import math
import os
import sys
from collections import Counter

import numpy as np
import shapely
from pyproj import Geod, Transformer
from shapely.geometry import shape

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PROC = os.path.join(ROOT, "data", "processed")
RAW = os.path.join(ROOT, "data", "raw")
CRS = "ESRI:102001"

# NRCan 2020 Land Cover class -> biome. Source: ClassIndex_v2.pdf (NALCMS Level II).
BIOMES = {
    1: "boreal_forest",      # Temperate or sub-polar needleleaf forest
    2: "boreal_forest",      # Sub-polar taiga needleleaf forest
    5: "temperate_forest",   # Temperate or sub-polar broadleaf deciduous forest
    6: "temperate_forest",   # Mixed forest
    8: "boreal_forest",      # Temperate or sub-polar shrubland
    10: "prairie_cropland",  # Temperate or sub-polar grassland
    11: "tundra",            # Sub-polar or polar shrubland-lichen-moss
    12: "tundra",            # Sub-polar or polar grassland-lichen-moss
    13: "tundra",            # Sub-polar or polar barren-lichen-moss
    14: "wetland",           # Wetland
    15: "prairie_cropland",  # Cropland
    16: "alpine_barren",     # Barren land
    17: "urban",             # Urban and built-up
    18: "water",             # Water
    19: "alpine_barren",     # Snow and ice
}

# Corridor insets (10 km). Members are CMA/CA names as published in the 2021
# boundary file; the inset covers their convex hull buffered by BUFFER_KM, clipped to land.
CORRIDORS = {
    "qc_windsor": ["Windsor", "London", "Kitchener - Cambridge - Waterloo", "Guelph", "Brantford", "Hamilton",
                   "St. Catharines - Niagara", "Toronto", "Oshawa", "Barrie", "Peterborough",
                   "Belleville - Quinte West", "Kingston", "Ottawa - Gatineau", "Montréal", "Sherbrooke",
                   "Drummondville", "Trois-Rivières", "Québec"],
    "bc_coast": ["Vancouver", "Abbotsford - Mission", "Chilliwack", "Squamish", "Victoria", "Duncan", "Nanaimo"],
    "ab_corridor": ["Calgary", "Red Deer", "Edmonton"],
}
BUFFER_KM = 15


def to_albers():
    t = Transformer.from_crs("EPSG:4326", CRS, always_xy=True)
    return lambda xy: np.column_stack(t.transform(xy[:, 0], xy[:, 1]))


def load_layer(name, key):
    path = os.path.join(PROC, "boundaries", f"{name}.geojson")
    feats = json.load(open(path, encoding="utf-8"))["features"]
    fwd = to_albers()
    geoms = [shapely.transform(shape(f["geometry"]), fwd) for f in feats]
    return [f["properties"][key] for f in feats], geoms, feats


def lattice(bounds, d):
    s = d / math.sqrt(3)
    minx, miny, maxx, maxy = bounds
    r0, r1 = math.floor(miny / (1.5 * s)) - 1, math.ceil(maxy / (1.5 * s)) + 1
    qs, rs = [], []
    for r in range(r0, r1 + 1):
        q0 = math.floor(minx / d - r / 2) - 1
        q1 = math.ceil(maxx / d - r / 2) + 1
        q = np.arange(q0, q1 + 1)
        qs.append(q)
        rs.append(np.full(q.shape, r))
    q, r = np.concatenate(qs), np.concatenate(rs)
    return q, r, d * (q + r / 2.0), 1.5 * s * r


def label_points(x, y, ids, geoms, fill=None):
    out = np.full(x.shape, fill, dtype=object)
    for uid, g in zip(ids, geoms):
        shapely.prepare(g)
        minx, miny, maxx, maxy = g.bounds
        m = (x >= minx) & (x <= maxx) & (y >= miny) & (y <= maxy)
        idx = np.nonzero(m)[0]
        if idx.size:
            inside = shapely.contains_xy(g, x[idx], y[idx])
            out[idx[inside]] = uid
    return out


def fill_nearest(x, y, labels, ids, geoms, max_km=10):
    """Assign unlabeled points to the nearest region within max_km.

    The ER/CD layers were generalized independently of the PR layer, so a few hex
    centres inside a province fall in slivers between ER/CD polygons.
    """
    from shapely.strtree import STRtree

    tree = STRtree(geoms)
    filled = 0
    for i in np.nonzero(labels == None)[0]:  # noqa: E711
        pt = shapely.Point(x[i], y[i])
        j = tree.nearest(pt)
        if geoms[j].distance(pt) <= max_km * 1000:
            labels[i] = ids[j]
            filled += 1
    return filled


def fix_province(x, y, pr, labels, ids, geoms):
    """Where a label's province prefix differs from the hex province, use the nearest same-province polygon."""
    fixed = 0
    by_pr = {}
    for uid, g in zip(ids, geoms):
        by_pr.setdefault(uid[:2], []).append((uid, g))
    for i in range(len(labels)):
        if labels[i] is not None and labels[i][:2] == pr[i]:
            continue
        pt = shapely.Point(x[i], y[i])
        cands = by_pr.get(pr[i], [])
        if cands:
            labels[i] = min(cands, key=lambda c: c[1].distance(pt))[0]
            fixed += 1
    return fixed


def hex_offsets(d, n_ring=(6, 12)):
    """Sample offsets inside a pointy-top hexagon: centre + rings at 0.45 and 0.85 of the apothem."""
    a = d / 2.0
    pts = [(0.0, 0.0)]
    for frac, n in zip((0.45, 0.85), n_ring):
        for k in range(n):
            ang = 2 * math.pi * k / n
            pts.append((frac * a * math.cos(ang), frac * a * math.sin(ang)))
    return np.array(pts)


def terrain(x, y, d):
    import rasterio

    path = os.path.join(RAW, "nrcan", "landcover-2020-overview.tif")
    with rasterio.open(path) as src:
        arr = src.read(1)
        inv = ~src.transform
        t = Transformer.from_crs(CRS, src.crs.to_string(), always_xy=True)
    off = hex_offsets(d)
    sx = (x[:, None] + off[None, :, 0]).ravel()
    sy = (y[:, None] + off[None, :, 1]).ravel()
    lx, ly = t.transform(sx, sy)
    col, row = inv * (np.asarray(lx), np.asarray(ly))
    col, row = np.floor(col).astype(int), np.floor(row).astype(int)
    ok = (row >= 0) & (row < arr.shape[0]) & (col >= 0) & (col < arr.shape[1])
    vals = np.zeros(sx.shape, dtype=int)
    vals[ok] = arr[row[ok], col[ok]]
    vals = vals.reshape(len(x), len(off))
    classes, biomes = [], []
    for v in vals:
        c = Counter(int(k) for k in v if k != 0)
        if not c:
            classes.append(None)
            biomes.append(None)
            continue
        cls = c.most_common(1)[0][0]
        classes.append(cls)
        biomes.append(BIOMES.get(cls))
    return classes, biomes


def hex_polygon_lonlat(x, y, d):
    s = d / math.sqrt(3)
    inv = Transformer.from_crs(CRS, "EPSG:4326", always_xy=True)
    angles = [math.radians(30 + 60 * k) for k in range(6)]  # pointy-top vertices
    vx = [x + s * math.cos(a) for a in angles]
    vy = [y + s * math.sin(a) for a in angles]
    return inv.transform(vx, vy)


def area_check(x, y, d, n=600, seed=7):
    """Geodesic (ellipsoidal) area of a sample of hexes vs the planar target."""
    rng = np.random.default_rng(seed)
    idx = rng.choice(len(x), size=min(n, len(x)), replace=False)
    geod = Geod(ellps="GRS80")
    target = math.sqrt(3) / 2 * d * d
    areas = []
    for i in idx:
        lon, lat = hex_polygon_lonlat(x[i], y[i], d)
        a, _ = geod.polygon_area_perimeter(lon, lat)
        areas.append(abs(a))
    areas = np.array(areas)
    return {
        "target_km2": round(target / 1e6, 4),
        "sampled": int(len(areas)),
        "mean_km2": round(float(areas.mean()) / 1e6, 4),
        "max_rel_dev_pct": round(float(np.max(np.abs(areas - target)) / target * 100), 5),
        "cv_pct": round(float(areas.std() / areas.mean() * 100), 5),
    }


def build_grid(d, clip=None, label="national"):
    pr_ids, pr_geoms, _ = load_layer("pr_2021", "PRUID")
    land = shapely.union_all(pr_geoms) if clip is None else clip
    q, r, x, y = lattice(land.bounds, d)
    pr = label_points(x, y, pr_ids, pr_geoms)
    keep = pr != None  # noqa: E711  (object array)
    if clip is not None:
        shapely.prepare(clip)
        keep &= shapely.contains_xy(clip, x, y)
    q, r, x, y, pr = q[keep], r[keep], x[keep], y[keep], pr[keep]
    er_ids, er_geoms, _ = load_layer("er_2021", "ERUID")
    cd_ids, cd_geoms, _ = load_layer("cd_2021", "CDUID")
    cma_ids, cma_geoms, _ = load_layer("cma_ca_2021", "CMAUID")
    er = label_points(x, y, er_ids, er_geoms)
    cd = label_points(x, y, cd_ids, cd_geoms)
    cma = label_points(x, y, cma_ids, cma_geoms)  # None is valid: outside every CMA/CA
    n_er, n_cd = fill_nearest(x, y, er, er_ids, er_geoms), fill_nearest(x, y, cd, cd_ids, cd_geoms)
    if n_er or n_cd:
        print(f"  {label}: filled {n_er} ER and {n_cd} CD labels from the nearest polygon (<= 10 km)")
    # Layers were generalized independently, so at provincial borders (e.g. 60°N) a centre can sit in an
    # AB polygon but an NT census division. ER/CD must nest in the hex's province: re-pick within it.
    f_er = fix_province(x, y, pr, er, er_ids, er_geoms)
    f_cd = fix_province(x, y, pr, cd, cd_ids, cd_geoms)
    if f_er or f_cd:
        print(f"  {label}: re-assigned {f_er} ER and {f_cd} CD labels to their own province")
    lc, biome = terrain(x, y, d)
    hexes = [{"q": int(q[i]), "r": int(r[i]), "x": round(float(x[i]), 1), "y": round(float(y[i]), 1),
              "pr": pr[i], "er": er[i], "cd": cd[i], "cma": cma[i], "lc": lc[i], "biome": biome[i]}
             for i in range(len(q))]
    print(f"  {label}: {len(hexes)} land hexes at {d / 1000:.0f} km")
    return hexes, (x, y)


def city_hexes(hexes, d):
    """Nearest land hex to each CMA/CA representative point (one per CMAUID)."""
    _, geoms, feats = load_layer("cma_ca_2021", "CMAUID")
    by_uid = {}
    for g, f in zip(geoms, feats):
        by_uid.setdefault(f["properties"]["CMAUID"], []).append((g, f["properties"]))
    xs = np.array([h["x"] for h in hexes])
    ys = np.array([h["y"] for h in hexes])
    cmas = np.array([h["cma"] or "" for h in hexes])
    out = {}
    for uid, parts in by_uid.items():
        g = shapely.union_all([p[0] for p in parts])
        largest = max(getattr(g, "geoms", [g]), key=lambda p: p.area)
        pt = largest.representative_point()
        d2 = (xs - pt.x) ** 2 + (ys - pt.y) ** 2
        # Prefer the nearest hex that belongs to this CMA/CA (Phase 5: Montréal's marker sat on a
        # non-CMA hex); CAs smaller than a hex have no own hex, so fall back to the nearest land hex.
        own = np.nonzero(cmas == uid)[0]
        i = int(own[np.argmin(d2[own])]) if own.size else int(np.argmin(d2))
        dist_km = math.hypot(xs[i] - pt.x, ys[i] - pt.y) / 1000
        out[uid] = {"q": hexes[i]["q"], "r": hexes[i]["r"], "cmatype": parts[0][1]["CMATYPE"],
                    "pruids": sorted({p[1]["PRUID"] for p in parts}), "dist_km": round(dist_km, 2)}
    return out


def corridor_clip(names):
    _, geoms, feats = load_layer("cma_ca_2021", "CMAUID")
    norm = lambda s: " ".join((s or "").replace("–", "-").split()).lower()
    import re
    base = lambda s: norm(re.sub(r"\s*\([^)]*part[^)]*\)\s*$", "", s or "", flags=re.I))
    wanted = {norm(n) for n in names}
    members = [g for g, f in zip(geoms, feats) if base(f["properties"]["CMANAME"]) in wanted]
    found = {base(f["properties"]["CMANAME"]) for f in feats if base(f["properties"]["CMANAME"]) in wanted}
    missing = wanted - found
    if missing:
        raise RuntimeError(f"corridor members not found in boundary file: {sorted(missing)}")
    hull = shapely.union_all(members).convex_hull.buffer(BUFFER_KM * 1000)
    return hull, sorted(found)


def write(name, obj):
    os.makedirs(os.path.join(PROC, "hex"), exist_ok=True)
    path = os.path.join(PROC, "hex", name)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"  wrote data/processed/hex/{name} ({os.path.getsize(path) / 1e6:.2f} MB)")


def main() -> int:
    d = 20000
    hexes, (x, y) = build_grid(d)
    meta = {"crs": CRS, "orientation": "pointy-top", "spacing_m": d, "hex_area_km2": round(math.sqrt(3) / 2 * d * d / 1e6, 4),
            "count": len(hexes), "area_check": area_check(x, y, d),
            "biomes": BIOMES, "biome_source": "data/raw/nrcan/ClassIndex_v2.pdf",
            "land_rule": "hex centre inside a 2021 province/territory cartographic polygon (repaired)"}
    cities = city_hexes(hexes, d)
    write("hex20_national.json", {"meta": meta, "cities": cities, "hexes": hexes})

    for key, names in CORRIDORS.items():
        clip, members = corridor_clip(names)
        sub, (sx, sy) = build_grid(10000, clip=clip, label=f"inset {key}")
        write(f"hex10_{key}.json", {"meta": {"crs": CRS, "orientation": "pointy-top", "spacing_m": 10000,
                                             "hex_area_km2": round(math.sqrt(3) / 2 * 1e8 / 1e6, 4),
                                             "count": len(sub), "members": members, "buffer_km": BUFFER_KM,
                                             "area_check": area_check(sx, sy, 10000, n=200)},
                                    "hexes": sub})
    print("  area check:", meta["area_check"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
