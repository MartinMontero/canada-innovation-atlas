"""Phase 1 normalization: repair the generalized boundary polygons.

StatCan's ArcGIS service only answers with server-side generalized geometry
(maxAllowableOffset 0.001 deg), and generalization leaves self-intersecting
polygons (Phase 2 finding F9: PR 11/13, ER 51/76, CD 139/293, CMA/CA 46/156,
FSA 300/1,643). This step reads data/raw/boundaries/*.geojson, applies
shapely.make_valid, keeps only polygonal parts, and writes
data/processed/boundaries/*.geojson. Raw files are never modified.

Builders and point-in-polygon tests must read the processed layer.

Usage:  .venv\\Scripts\\python -m pipeline.sources.normalize_boundaries
"""
import hashlib
import json
import os
import sys

from shapely.geometry import MultiPolygon, Polygon, mapping, shape
from shapely.validation import make_valid

from pipeline.sources.fetch import ROOT

RAW = os.path.join(ROOT, "data", "raw", "boundaries")
OUT = os.path.join(ROOT, "data", "processed", "boundaries")
LAYERS = ["pr_2021", "er_2021", "cd_2021", "cma_ca_2021", "fsa_2021"]


def polygonal(geom):
    """Keep only polygon parts (make_valid can emit lines/points along slivers)."""
    if isinstance(geom, (Polygon, MultiPolygon)):
        return geom
    parts = []
    for g in getattr(geom, "geoms", []):
        if isinstance(g, Polygon):
            parts.append(g)
        elif isinstance(g, MultiPolygon):
            parts.extend(g.geoms)
    return MultiPolygon(parts) if parts else None


def normalize(name):
    src = os.path.join(RAW, f"{name}.geojson")
    with open(src, "rb") as fh:
        raw_bytes = fh.read()
    feats = json.loads(raw_bytes)["features"]
    fixed, repaired = [], 0
    for f in feats:
        g = shape(f["geometry"])
        if not g.is_valid:
            g = polygonal(make_valid(g))
            repaired += 1
        if g is None or g.is_empty or not g.is_valid:
            raise RuntimeError(f"{name}: could not repair feature {f['properties']}")
        fixed.append({"type": "Feature", "properties": f["properties"], "geometry": mapping(g)})
    os.makedirs(OUT, exist_ok=True)
    out = {
        "type": "FeatureCollection",
        "provenance": {
            "derived_from": f"data/raw/boundaries/{name}.geojson",
            "raw_sha256": hashlib.sha256(raw_bytes).hexdigest(),
            "method": "shapely.make_valid on invalid features, polygonal parts kept",
            "features_repaired": repaired,
        },
        "features": fixed,
    }
    with open(os.path.join(OUT, f"{name}.geojson"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False)
    print(f"  {name}: {len(fixed)} features, {repaired} repaired")
    return repaired


def main() -> int:
    for name in LAYERS:
        normalize(name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
