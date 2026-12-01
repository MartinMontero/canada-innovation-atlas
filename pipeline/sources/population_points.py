"""Worker F: 2021 dissemination-block representative points (StatCan ArcGIS REST) for SPEC F10.

Population weighting of postal areas (FSA) needs to know where people live inside each FSA. The 2021
dissemination-block layer carries a representative point per block (DBRPLAMX/DBRPLAMY, Statistics Canada
Lambert, EPSG:3347) and its DBUID, whose first 8 digits are the dissemination area (DAUID). Populations come
from 98-10-0015-01 (dissemination areas) via WDS, fetched by statcan_wds.py.

Attributes only (no geometry), one province at a time, paged by offset: about 500,000 blocks.
Writes data/raw/population/db_points_<PRUID>.json and records each file in data/manifest.json.

Usage:  .venv\\Scripts\\python -m pipeline.sources.population_points [PRUID ...]
"""
import hashlib
import json
import os
import sys
import time
import urllib.parse

from pipeline.sources.fetch import RAW, get_json, log_issue, now_iso, record

WORKER = "F"
LAYER = "https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/13/query"
PROVINCES = ["10", "11", "12", "13", "24", "35", "46", "47", "48", "59", "60", "61", "62"]
PAGE = 4000


def query(params, tries=4):
    last = None
    for attempt in range(tries):
        try:
            _, j = get_json(LAYER + "?" + urllib.parse.urlencode(params), timeout=300)
            if "error" in j:
                raise RuntimeError(json.dumps(j["error"])[:300])
            return j
        except Exception as exc:  # 504s from the gateway are common under load
            last = exc
            time.sleep(10 * (attempt + 1))
    raise last


def fetch_province(pr):
    rel = f"population/db_points_{pr}.json"
    if os.path.exists(os.path.join(RAW, rel)):
        print(f"  {pr}: already downloaded")
        return True
    where = f"PRUID='{pr}'"
    try:
        n = query({"where": where, "returnCountOnly": "true", "f": "json"})["count"]
        pts, offset = [], 0
        while offset < n:
            j = query({"where": where, "outFields": "DBUID,DBRPLAMX,DBRPLAMY", "returnGeometry": "false",
                       "orderByFields": "OBJECTID", "resultOffset": offset, "resultRecordCount": PAGE, "f": "json"})
            batch = [f["attributes"] for f in j.get("features") or []]
            if not batch:
                raise RuntimeError(f"empty page at offset {offset} of {n}")
            pts += [[a["DBUID"], a["DBRPLAMX"], a["DBRPLAMY"]] for a in batch]
            offset += len(batch)
        if len(pts) != n:
            raise RuntimeError(f"got {len(pts)} blocks, service count says {n}")
    except Exception as exc:
        log_issue(WORKER, f"ArcGIS dissemination blocks PRUID {pr}", LAYER, f"{type(exc).__name__}: {exc}")
        print(f"  {pr}: FAILED ({exc})")
        return False
    body = json.dumps({"pruid": pr, "crs": "EPSG:3347", "fields": ["DBUID", "DBRPLAMX", "DBRPLAMY"], "blocks": pts},
                      separators=(",", ":")).encode("utf-8")
    path = os.path.join(RAW, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(body)
    record({"local_path": "data/raw/" + rel, "source": "Statistics Canada 2021 cartographic boundaries (ArcGIS REST)",
            "source_url": LAYER, "table_id": "layer 13 (dissemination blocks)", "data_year": 2021,
            "fetched_at": now_iso(), "http_status": 200, "sha256": hashlib.sha256(body).hexdigest(),
            "bytes": len(body), "is_estimated": False, "worker": WORKER,
            "notes": f"PRUID {pr}: {len(pts)} block representative points (attributes only), for F10 weights"})
    print(f"  {pr}: {len(pts)} blocks")
    return True


def main(argv=None) -> int:
    prs = (sys.argv[1:] if argv is None else argv) or PROVINCES
    ok = sum(fetch_province(p) for p in prs)
    return 0 if ok == len(prs) else 1


if __name__ == "__main__":
    sys.exit(main())
