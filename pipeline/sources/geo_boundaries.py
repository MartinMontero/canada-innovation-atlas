"""Worker A: 2021 SGC boundary files and NRCan 2020 land cover overview.

Boundaries: Statistics Canada 2021 cartographic boundary files (shapefile ZIPs).
Land cover: NRCan 2020 Land Cover of Canada (30 m) as a Cloud-Optimized GeoTIFF.
Only a decimated read is made, so GDAL fetches the internal overviews through
HTTP range requests instead of the full multi-GB raster.

Usage:  .venv\\Scripts\\python -m pipeline.sources.geo_boundaries
"""
import json
import os
import sys

from pipeline.sources.fetch import RAW, USER_AGENT, download, log_issue, now_iso, record

WORKER = "A"
# The www12 ZIP downloads return HTTP 403 (bot verification) to scripted clients,
# so boundaries come from StatCan's official ArcGIS REST service instead.
ARCGIS = "https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer"
# The service returns HTTP 500 for full-resolution province polygons, so geometry
# is generalized server-side. 0.001 degrees is about 100 m, far below the 20 km
# (and 10 km inset) hex spacing.
MAX_OFFSET_DEG = 0.001

# (layer id, output name, label, page size)
BOUNDARIES = [
    (0, "pr_2021", "Provinces and territories (cartographic), 2021", 2),
    (2, "er_2021", "Economic regions (cartographic), 2021", 10),
    (4, "cd_2021", "Census divisions (cartographic), 2021", 25),
    (6, "cma_ca_2021", "Census metropolitan areas and census agglomerations (cartographic), 2021", 50),
    (14, "fsa_2021", "Forward sortation areas (cartographic), 2021, for postal-code geocoding", 100),
]

LANDCOVER_URL = (
    "https://datacube-prod-data-public.s3.ca-central-1.amazonaws.com/"
    "store/land/landcover/landcover-2020-classification.tif"
)
OVERVIEW_MAX_PX = 2048  # longest side of the decimated read


def fetch_layer(layer_id, name, label, page_size):
    import hashlib
    import urllib.parse

    from pipeline.sources.fetch import get_json

    base = f"{ARCGIS}/{layer_id}/query"
    count_url = f"{base}?where=1%3D1&returnCountOnly=true&f=json"
    try:
        _, c = get_json(count_url)
        expected = c["count"]
        features, offset = [], 0
        while offset < expected:
            q = {"where": "1=1", "outFields": "*", "outSR": 4326, "f": "geojson",
                 "orderByFields": "OBJECTID", "resultOffset": offset, "resultRecordCount": page_size,
                 "geometryPrecision": 5, "maxAllowableOffset": MAX_OFFSET_DEG}
            _, page = get_json(f"{base}?{urllib.parse.urlencode(q)}", timeout=600)
            batch = page.get("features") or []
            if not batch:
                raise RuntimeError(f"empty page at offset {offset} of {expected}")
            features.extend(batch)
            offset += len(batch)
        if len(features) != expected:
            raise RuntimeError(f"got {len(features)} features, service count says {expected}")
    except Exception as exc:
        log_issue(WORKER, f"ArcGIS layer {layer_id} ({name})", base, f"{type(exc).__name__}: {exc}")
        return False

    rel = f"boundaries/{name}.geojson"
    path = os.path.join(RAW, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    body = json.dumps({"type": "FeatureCollection", "features": features}, ensure_ascii=False).encode("utf-8")
    with open(path, "wb") as fh:
        fh.write(body)
    record({
        "local_path": "data/raw/" + rel, "source": "Statistics Canada 2021 cartographic boundaries (ArcGIS REST)",
        "source_url": base, "table_id": f"layer {layer_id}", "data_year": 2021, "fetched_at": now_iso(),
        "http_status": 200, "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body),
        "is_estimated": False, "worker": WORKER,
        "notes": f"{label}; {len(features)} features; outSR 4326, geometryPrecision 5, "
                 f"maxAllowableOffset {MAX_OFFSET_DEG} deg (server-side generalization)",
    })
    print(f"  {name}: {len(features)} features")
    return True


def fetch_boundaries():
    return sum(fetch_layer(*b) for b in BOUNDARIES)


def fetch_landcover_overview():
    try:
        import numpy as np
        import rasterio
        from rasterio.enums import Resampling
    except ImportError as exc:
        log_issue(WORKER, "NRCan land cover", LANDCOVER_URL, f"rasterio not installed: {exc}")
        return False

    env = {"GDAL_HTTP_USERAGENT": USER_AGENT, "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
           "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif"}
    out_dir = os.path.join(RAW, "nrcan")
    os.makedirs(out_dir, exist_ok=True)
    out_tif = os.path.join(out_dir, "landcover-2020-overview.tif")
    try:
        with rasterio.Env(**env), rasterio.open("/vsicurl/" + LANDCOVER_URL) as src:
            scale = max(src.width, src.height) / OVERVIEW_MAX_PX
            w, h = int(src.width / scale), int(src.height / scale)
            data = src.read(1, out_shape=(h, w), resampling=Resampling.nearest)
            transform = src.transform * src.transform.scale(src.width / w, src.height / h)
            profile = src.profile.copy()
            profile.update(width=w, height=h, transform=transform, driver="GTiff",
                           compress="deflate", tiled=False)
            for k in ("blockxsize", "blockysize", "interleave"):
                profile.pop(k, None)
            info = {
                "source_crs": str(src.crs), "source_size": [src.width, src.height],
                "source_res_m": list(src.res), "overviews": src.overviews(1),
                "out_size": [w, h], "nodata": src.nodata,
                "classes_present": sorted(int(v) for v in np.unique(data)),
            }
        with rasterio.open(out_tif, "w", **profile) as dst:
            dst.write(data, 1)
    except Exception as exc:
        log_issue(WORKER, "NRCan land cover", LANDCOVER_URL, f"COG overview read failed: {type(exc).__name__}: {exc}")
        return False

    with open(os.path.join(out_dir, "landcover-2020-overview.json"), "w", encoding="utf-8") as fh:
        json.dump(info, fh, indent=2)
    record({
        "local_path": "data/raw/nrcan/landcover-2020-overview.json", "source": "NRCan 2020 Land Cover of Canada",
        "source_url": LANDCOVER_URL, "table_id": "landcover-2020-classification", "data_year": 2020,
        "fetched_at": now_iso(), "http_status": 200, "sha256": None, "bytes": None, "is_estimated": False,
        "worker": WORKER, "notes": "metadata of the decimated read: source CRS, size, overviews, classes present",
    })
    record({
        "local_path": "data/raw/nrcan/landcover-2020-overview.tif", "source": "NRCan 2020 Land Cover of Canada",
        "source_url": LANDCOVER_URL, "table_id": "landcover-2020-classification", "data_year": 2020,
        "fetched_at": now_iso(), "http_status": 200, "sha256": None,
        "bytes": os.path.getsize(out_tif), "is_estimated": False, "worker": WORKER,
        "notes": f"decimated nearest-neighbour read via COG range requests; {json.dumps(info)[:400]}",
    })
    print(f"  land cover overview {info['out_size']} from {info['source_size']}, classes {info['classes_present']}")
    return True


def main() -> int:
    b = fetch_boundaries()
    print(f"Worker A: boundaries {b}/{len(BOUNDARIES)}")
    lc = fetch_landcover_overview()
    print(f"Worker A: land cover overview {'OK' if lc else 'FAIL'}")
    return 0 if b == len(BOUNDARIES) and lc else 1


if __name__ == "__main__":
    sys.exit(main())
