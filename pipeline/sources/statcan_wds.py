"""Worker B: Statistics Canada WDS tables (population, GDP, R&D, business dynamics).

For each table: fetch cube metadata (release time, reference period), resolve
the full-table CSV ZIP via getFullTableDownloadCSV, and download it.

Usage:  .venv\\Scripts\\python -m pipeline.sources.statcan_wds
"""
import json
import os
import sys

from pipeline.sources.fetch import RAW, download, get_json, log_issue, now_iso, record

WORKER = "B"
WDS = "https://www150.statcan.gc.ca/t1/wds/rest"

# (PID with dashes, purpose)
TABLES = [
    ("17-10-0005-01", "Population estimates, provinces/territories"),
    ("17-10-0135-01", "Population estimates, CMAs/CAs"),
    ("36-10-0468-01", "GDP at basic prices, CMAs"),
    ("36-10-0222-01", "GDP, provinces/territories"),
    ("27-10-0273-01", "GERD by funder and performer (incl. CMA)"),
    ("27-10-0359-01", "GERD as a share of GDP"),
    ("27-10-0360-01", "GERD by performing sector share"),
    ("27-10-0363-01", "R&D related table cited in framework"),
    ("27-10-0024-01", "BERD"),
    ("27-10-0334-01", "BERD"),
    ("33-10-0304-01", "Business counts"),
    ("33-10-0164-01", "Business dynamics"),
    ("33-10-0722-01", "Experimental business openings/closures"),
    ("33-10-0219-01", "BIGS"),
    ("33-10-0221-01", "BIGS"),
    # Current replacements found via getAllCubesListLite (2026-11-29). The framework's
    # 17-10-0135-01 is archived (2016 boundaries), 27-10-0024-01 is archived (ends 2013),
    # and 33-10-0304-01 is the December 2020 business-count release.
    ("17-10-0148-01", "Population estimates, CMAs/CAs, 2021 boundaries (replaces 17-10-0135-01)"),
    ("27-10-0341-01", "BERD characteristics by industry group (active; replaces archived 27-10-0024-01)"),
    ("33-10-1174-01", "Canadian Business Counts, with employees, June 2026 (replaces 33-10-0304-01)"),
    ("33-10-1176-01", "Canadian Business Counts, with employees, CMAs and CSDs, June 2026"),
    # Atlas of AI (CUSTOM_SPEC C6): business AI adoption, Canadian Survey on Business Conditions.
    ("33-10-1167-01", "Atlas of AI: business use of AI over the last 12 months, Q2 2026"),
    ("33-10-1207-01", "Atlas of AI: business plans to use AI over the next 12 months, Q3 2026"),
    # Phase 3: per-capita denominators for the 76 economic regions.
    ("17-10-0150-01", "Population estimates, economic regions, 2021 boundaries"),
    # F10: 2021 Census populations for population-weighted FSA -> CMA/CA and ER shares.
    ("98-10-0015-01", "2021 Census population: provinces, CSDs and dissemination areas (F10 weights)"),
    ("98-10-0019-01", "2021 Census population: forward sortation areas (F10 check)"),
    # Census 2021 labour profile: STEM occupations by CMA/CA (talent lens).
    ("98-10-0454-01", "2021 Census: occupation (STEM and non-STEM), CMAs and CAs"),
    # Startup and scale-up stages: the BIGS and business-dynamics tables above are Canada-wide only.
    ("33-10-0270-01", "Experimental business openings and closures: provinces and CMAs, seasonally adjusted (startup stage)"),
    ("33-10-0143-01", "High-growth enterprises by employees and revenue (scale-up stage)"),
]
SUPERSEDED = {"17-10-0135-01", "27-10-0024-01", "33-10-0304-01"}


def pid8(pid: str) -> str:
    """'17-10-0005-01' -> '17100005' (WDS uses the 8-digit cube id)."""
    return pid.replace("-", "")[:8]


def fetch_table(pid: str, purpose: str) -> dict:
    pid_num = pid8(pid)
    result = {"pid": pid, "purpose": purpose}

    meta_url = f"{WDS}/getCubeMetadata"
    try:
        status, meta = get_json(meta_url, data=[{"productId": int(pid_num)}])
        obj = meta[0] if isinstance(meta, list) and meta else {}
        if obj.get("status") != "SUCCESS":
            log_issue(WORKER, pid, meta_url, f"metadata status {obj.get('status')!r}: {json.dumps(obj)[:300]}")
            result["metadata"] = None
        else:
            m = obj["object"]
            result["metadata"] = {
                "title_en": m.get("cubeTitleEn"),
                "title_fr": m.get("cubeTitleFr"),
                "release_time": m.get("releaseTime"),
                "cube_start_date": m.get("cubeStartDate"),
                "cube_end_date": m.get("cubeEndDate"),
                "archive_status": m.get("archiveStatusEn"),
                "frequency_code": m.get("frequencyCode"),
                "geography": [d.get("dimensionNameEn") for d in m.get("dimension", [])],
            }
    except Exception as exc:
        log_issue(WORKER, pid, meta_url, f"metadata request failed: {type(exc).__name__}: {exc}")
        result["metadata"] = None

    csv_url = f"{WDS}/getFullTableDownloadCSV/{pid_num}/en"
    try:
        status, info = get_json(csv_url)
        if info.get("status") != "SUCCESS":
            log_issue(WORKER, pid, csv_url, f"CSV link status {info.get('status')!r}: {json.dumps(info)[:300]}")
            return result
        zip_url = info["object"]
    except Exception as exc:
        log_issue(WORKER, pid, csv_url, f"CSV link request failed: {type(exc).__name__}: {exc}")
        return result

    md = result.get("metadata") or {}
    end = (md.get("cube_end_date") or "")[:4] or None
    path = download(
        zip_url, f"statcan/{pid_num}-eng.zip", worker=WORKER, source="Statistics Canada WDS",
        table_id=pid, data_year=end, notes=f"{purpose}; released {md.get('release_time')}",
    )
    result["local_path"] = path
    return result


def main(argv=None) -> int:
    # --only 98-10-0015-01,98-10-0019-01 fetches just those tables and merges their metadata.
    argv = sys.argv[1:] if argv is None else argv
    only = set(argv[argv.index("--only") + 1].split(",")) if "--only" in argv else None
    results = [fetch_table(pid, purpose) for pid, purpose in TABLES if only is None or pid in only]
    out = os.path.join(RAW, "statcan", "_cube_metadata.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    tables = results
    if only is not None and os.path.exists(out):
        kept = [t for t in json.load(open(out, encoding="utf-8"))["tables"] if t["pid"] not in only]
        tables = kept + results
    with open(out, "w", encoding="utf-8") as fh:
        json.dump({"fetched_at": now_iso(), "tables": tables}, fh, indent=2, ensure_ascii=False)
    record({
        "local_path": "data/raw/statcan/_cube_metadata.json", "source": "Statistics Canada WDS",
        "source_url": f"{WDS}/getCubeMetadata", "table_id": None, "data_year": None,
        "fetched_at": now_iso(), "http_status": 200, "sha256": None, "bytes": os.path.getsize(out),
        "is_estimated": False, "worker": WORKER, "notes": "cube metadata for all Worker B tables",
    })
    ok = sum(1 for r in results if r.get("local_path"))
    print(f"Worker B: {ok}/{len(results)} tables downloaded")
    for r in results:
        md = r.get("metadata") or {}
        print(f"  {r['pid']}: {'OK ' if r.get('local_path') else 'FAIL'} released={md.get('release_time')} end={md.get('cube_end_date')} title={md.get('title_en')}")
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
