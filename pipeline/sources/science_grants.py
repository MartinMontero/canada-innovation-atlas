"""Worker C: science output (OpenAlex) and federal research grants (open.canada.ca).

OpenAlex (no key, no personal contact details sent):
  * Canadian institutions with geocodes
  * works 2021-2025 grouped by institution
  * top-10%-cited works 2021-2025 grouped by institution
open.canada.ca CKAN:
  * CIHR grants & awards dataset 49edb1d7-5cb4-4fa7-897c-515d1aad5da3
  * Proactive Disclosure Grants & Contributions (NSERC, CIHR, SSHRC, NRC-IRAP, ISED/SIF)
  * discovery search for Canada Research Chairs / CIFAR AI Chairs datasets (CUSTOM_SPEC C2)

The 3x single-institution spike cap is a builder rule (Phase 3); raw data is stored unmodified.

Usage:  .venv\\Scripts\\python -m pipeline.sources.science_grants [--skip-large]
"""
import json
import os
import sys
import time
import urllib.parse

from pipeline.sources.fetch import RAW, download, get_json, log_issue, now_iso, record

WORKER = "C"
OA = "https://api.openalex.org"
CKAN = "https://open.canada.ca/data/api/action"

CIHR_PACKAGE = "49edb1d7-5cb4-4fa7-897c-515d1aad5da3"
PD_GRANTS_PACKAGE = "432527ab-7aac-45b5-81d6-7597107a7013"
NSERC_PACKAGE = "c1b0f627-8c29-427c-ab73-33968ad9176e"
SSHRC_PACKAGE = "b4e2b302-9bc6-4b33-b880-6496f8cef0f1"
FISCAL_2021_2025 = ("202122", "202223", "202324", "202425", "202526",
                    "2021-2022", "2022-2023", "2023-2024", "2024-2025", "2025-2026")


FY_TOKENS = tuple(f"fy{y}" for y in range(2021, 2026)) + tuple(f"fyr{y}" for y in range(2021, 2026))


def in_window(res):
    """Keep award files for fiscal 2021-22..2025-26, plus metadata/definition files.

    Matches CIHR ('202122', '2021-2022'), NSERC ('FY2021') and SSHRC ('FYR2021')
    naming. Partner and co-applicant files are not needed for the Science stage.
    """
    text = ((res.get("url") or "") + " " + (res.get("name") or "")).lower()
    if "metadata" in text or "dictionary" in text or "definition" in text:
        return True
    if "partner" in text or "co-app" in text or "coapp" in text:
        return False
    return any(fy in text for fy in FISCAL_2021_2025 + FY_TOKENS)
DISCOVERY_QUERIES = ["Canada Research Chairs", "CIFAR AI Chairs", "NSERC awards", "SSHRC awards"]


def save_json(rel, obj, *, source, url, notes=None, data_year=None):
    path = os.path.join(RAW, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=1, ensure_ascii=False)
    record({
        "local_path": "data/raw/" + rel, "source": source, "source_url": url, "table_id": None,
        "data_year": data_year, "fetched_at": now_iso(), "http_status": 200, "sha256": None,
        "bytes": os.path.getsize(path), "is_estimated": False, "worker": WORKER, "notes": notes,
    })
    return path


def oa_paged(path, params, max_pages=50):
    """Cursor-page an OpenAlex list endpoint."""
    results, cursor, pages = [], "*", 0
    key = os.environ.get("OPENALEX_API_KEY")  # OpenAlex returns 401 without a key; never commit it
    while cursor and pages < max_pages:
        q = dict(params, cursor=cursor)
        if key:
            q["api_key"] = key
        url = f"{OA}/{path}?{urllib.parse.urlencode(q)}"
        _, data = get_json(url)
        results.extend(data.get("results") or data.get("group_by") or [])
        cursor = (data.get("meta") or {}).get("next_cursor")
        pages += 1
        time.sleep(0.2)
    return results


def fetch_openalex():
    ok = True
    try:
        inst = oa_paged("institutions", {"filter": "country_code:ca", "per_page": 200})
        save_json("openalex/institutions_ca.json", inst, source="OpenAlex",
                  url=f"{OA}/institutions?filter=country_code:ca",
                  notes=f"{len(inst)} Canadian institutions with geo and counts_by_year")
        print(f"  OpenAlex institutions: {len(inst)}")
    except Exception as exc:
        ok = False
        log_issue(WORKER, "OpenAlex institutions", f"{OA}/institutions", f"{type(exc).__name__}: {exc}")

    for label, extra in (("works", ""), ("top10pct", ",citation_normalized_percentile.is_in_top_10_percent:true")):
        flt = f"institutions.country_code:ca,publication_year:2021-2025{extra}"
        try:
            groups = oa_paged("works", {"filter": flt, "group_by": "authorships.institutions.lineage", "per_page": 200})
            save_json(f"openalex/{label}_2021_2025_by_institution.json", groups, source="OpenAlex",
                      url=f"{OA}/works?filter={flt}&group_by=authorships.institutions.lineage",
                      data_year="2021-2025", notes=f"{len(groups)} institution groups (lineage, all countries' co-authors included)")
            print(f"  OpenAlex {label} groups: {len(groups)}")
        except Exception as exc:
            ok = False
            log_issue(WORKER, f"OpenAlex {label}", f"{OA}/works?filter={flt}", f"{type(exc).__name__}: {exc}")
    return ok


def ckan_package(pkg_id):
    url = f"{CKAN}/package_show?id={pkg_id}"
    _, data = get_json(url)
    if not data.get("success"):
        raise RuntimeError(f"CKAN package_show failed for {pkg_id}")
    return url, data["result"]


def fetch_package(pkg_id, label, *, only_formats=("CSV",), name_filter=None, skip_large=False, max_bytes=None):
    try:
        url, pkg = ckan_package(pkg_id)
    except Exception as exc:
        log_issue(WORKER, label, f"{CKAN}/package_show?id={pkg_id}", f"{type(exc).__name__}: {exc}")
        return 0
    save_json(f"open_canada/{pkg_id}_package.json", pkg, source="open.canada.ca CKAN", url=url,
              notes=f"{label}: package metadata and resource list")
    n = 0
    for res in pkg.get("resources", []):
        fmt = (res.get("format") or "").upper()
        name = res.get("name") or res.get("id")
        lang = res.get("language") or []
        if only_formats and fmt not in only_formats:
            continue
        if name_filter and not name_filter(res):
            continue
        if lang and "en" not in lang:
            continue
        size = res.get("size") or 0
        if skip_large and max_bytes and size and int(size) > max_bytes:
            log_issue(WORKER, label, res.get("url"), f"skipped by --skip-large (size {size} bytes)")
            continue
        url = res["url"]
        if url.startswith("http://"):
            url = "https://" + url[len("http://"):]  # never fetch government data unencrypted
        fname = os.path.basename(urllib.parse.urlparse(url).path) or f"{res['id']}.{fmt.lower()}"
        if os.path.exists(os.path.join(RAW, "open_canada", pkg_id, fname)):
            print(f"    already downloaded: {fname}")
            n += 1
            continue
        if download(url, f"open_canada/{pkg_id}/{fname}", worker=WORKER, source=f"open.canada.ca: {label}",
                    table_id=res.get("id"), data_year=None, notes=name, timeout=1800):
            n += 1
    print(f"  {label}: {n} resource(s) downloaded")
    return n


def discovery():
    found = {}
    for q in DISCOVERY_QUERIES:
        url = f"{CKAN}/package_search?q={urllib.parse.quote(q)}&rows=10"
        try:
            _, data = get_json(url)
            found[q] = [
                {"id": r["id"], "title": (r.get("title_translated") or {}).get("en") or r.get("title"),
                 "org": (r.get("organization") or {}).get("title"),
                 "formats": sorted({(x.get("format") or "").upper() for x in r.get("resources", [])})}
                for r in data.get("result", {}).get("results", [])
            ]
        except Exception as exc:
            log_issue(WORKER, f"discovery '{q}'", url, f"{type(exc).__name__}: {exc}")
    save_json("open_canada/_discovery_research_chairs.json", found, source="open.canada.ca CKAN",
              url=f"{CKAN}/package_search", notes="candidate datasets for CUSTOM_SPEC C2 (research chairs)")
    for q, rows in found.items():
        print(f"  discovery '{q}': {len(rows)} hit(s); first: {rows[0]['title'] if rows else '-'}")


def main(argv=None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    skip_large = "--skip-large" in argv
    skipped = "--skip-openalex" in argv
    ok = fetch_openalex() if not skipped else None
    cihr = fetch_package(CIHR_PACKAGE, "CIHR grants and awards", only_formats=("XLSX", "CSV"), name_filter=in_window)
    nserc = fetch_package(NSERC_PACKAGE, "NSERC awards data", only_formats=("CSV",), name_filter=in_window)
    sshrc = fetch_package(SSHRC_PACKAGE, "SSHRC expenditures file", only_formats=("CSV",), name_filter=in_window)
    pd = fetch_package(PD_GRANTS_PACKAGE, "Proactive Disclosure Grants and Contributions",
                       name_filter=lambda r: "grants" in (r.get("url") or "").lower() and "nil" not in (r.get("url") or "").lower(),
                       skip_large=skip_large, max_bytes=500_000_000)
    discovery()
    oa = "SKIPPED" if skipped else ("OK" if ok else "FAIL")
    print(f"Worker C: openalex={oa} cihr={cihr} nserc={nserc} sshrc={sshrc} proactive_disclosure={pd}")
    # A skipped OpenAlex run is incomplete, not a success.
    return 0 if ok and cihr and nserc and sshrc and pd else 1


if __name__ == "__main__":
    sys.exit(main())
