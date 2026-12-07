"""Worker F: register Statistics Canada 2021 census files that the owner downloaded in a browser (SPEC F10).

statcan.gc.ca refuses automated clients, and the ArcGIS dissemination-block layer that
pipeline.sources.population_points reads returned HTTP 504 on every request from 2026-11-30 to 2026-12-02
(data/ISSUES.md). These two official files carry the same information:

  2021_92-151_X.zip     Geographic Attribute File (92-151-X): every dissemination block (DB) with its 2021
                        population (DBPOP2021_IDPOP2021) and the population-weighted representative point of
                        its dissemination area (DARPLAMX/DARPLAMY). Blank population = incompletely enumerated
                        Indian reserve or settlement (reference guide 92-151-G, "Attribute accuracy").
  ldb_000b21a_e.zip     Dissemination Block Cartographic Boundary File (92-163-X2021001), shapefile: its
                        attribute table holds each block's representative point (DBRPLAMX/DBRPLAMY). It omits
                        blocks that lie entirely in coastal waters (92-151-G, "Comparison to other products").
  92-151-g2021001-eng.pdf  The GAF reference guide (record layout), kept as documentation.

Both use Statistics Canada Lambert (NAD83, EPSG:3347). Licence: Open Government Licence - Canada.

Each file is checked (zip integrity, expected members and columns) before it is copied into
data/raw/population/ and recorded in data/manifest.json. A different file never silently replaces one already
registered: pass --replace, and the change is recorded.

Usage:  .venv\\Scripts\\python -m pipeline.sources.census_files [--replace] <file> [<file> ...]
"""
import csv
import os
import shutil
import struct
import sys
import zipfile

from pipeline.sources.fetch import RAW, log_issue, now_iso, record, sha256_file

WORKER = "F"
FILES = {
    "2021_92-151_X.zip": {
        "source": "Statistics Canada, 2021 Census Geographic Attribute File (92-151-X)",
        "source_url": "https://www12.statcan.gc.ca/census-recensement/2021/geo/aip-pia/attribute-attribs/index2021-eng.cfm?year=2021",
        "table_id": "92-151-X",
        "member": "2021_92-151_X.csv",
        "columns": ["DBUID_IDIDU", "DBPOP2021_IDPOP2021", "DAUID_ADIDU", "DARPLAMX_ADLAMX", "DARPLAMY_ADLAMY"],
    },
    "ldb_000b21a_e.zip": {
        "source": "Statistics Canada, 2021 Dissemination Block Cartographic Boundary File (92-163-X2021001)",
        "source_url": "https://www12.statcan.gc.ca/census-recensement/2021/geo/sip-pis/boundary-limites/files-fichiers/ldb_000b21a_e.zip",
        "table_id": "92-163-X2021001",
        "member": "ldb_000b21a_e.dbf",
        "columns": ["DBUID", "DBRPLAMX", "DBRPLAMY"],
    },
    "92-151-g2021001-eng.pdf": {
        "source": "Statistics Canada, Geographic Attribute File, Reference Guide, Census year 2021 (92-151-G)",
        "source_url": "https://www12.statcan.gc.ca/census-recensement/2021/geo/ref/guide/index2021-eng.cfm?year=21",
        "table_id": "92-151-G",
    },
}


def dbf_fields(fh):
    """Field names of a dBase table (shapefile attribute table)."""
    head = fh.read(32)
    header_len = struct.unpack("<H", head[8:10])[0]
    desc = fh.read(header_len - 32)
    return [desc[i:i + 11].split(b"\0")[0].decode("ascii") for i in range(0, len(desc) - 1, 32)]


def check(path, spec):
    """Raise ValueError unless the file is the one described in FILES."""
    name = os.path.basename(path)
    if name.endswith(".pdf"):
        with open(path, "rb") as fh:
            if fh.read(5) != b"%PDF-":
                raise ValueError(f"{name} is not a PDF")
        return
    with zipfile.ZipFile(path) as z:
        bad = z.testzip()
        if bad:
            raise ValueError(f"{name}: corrupt member {bad}")
        if spec["member"] not in z.namelist():
            raise ValueError(f"{name}: {spec['member']} missing (has {z.namelist()})")
        with z.open(spec["member"]) as fh:
            if spec["member"].endswith(".csv"):
                cols = next(csv.reader([fh.readline().decode("latin-1").lstrip("﻿ï»¿")]))
            else:
                cols = dbf_fields(fh)
    missing = [c for c in spec["columns"] if c not in cols]
    if missing:
        raise ValueError(f"{name}: expected columns missing: {missing}")


def register(src, replace=False):
    name = os.path.basename(src)
    spec = FILES.get(name)
    if spec is None:
        print(f"  {name}: not a file this worker knows ({', '.join(FILES)})")
        return False
    try:
        check(src, spec)
    except (ValueError, zipfile.BadZipFile) as exc:
        log_issue(WORKER, spec["source"], spec["source_url"], f"owner download rejected: {exc}")
        print(f"  {name}: REJECTED ({exc})")
        return False
    rel = f"population/{name}"
    dest = os.path.join(RAW, rel)
    new_sha = sha256_file(src)
    note = "downloaded by the owner in a browser (statcan.gc.ca refuses automated clients)"
    if os.path.exists(dest):
        old_sha = sha256_file(dest)
        if old_sha == new_sha:
            print(f"  {name}: already registered (sha256 {new_sha[:12]})")
        elif not replace:
            print(f"  {name}: a different copy is already registered; pass --replace to swap it")
            return False
        else:
            note += f"; replaced an earlier copy with sha256 {old_sha}"
    if not os.path.exists(dest) or sha256_file(dest) != new_sha:
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.copyfile(src, dest)
    record({"local_path": "data/raw/" + rel, "source": spec["source"], "source_url": spec["source_url"],
            "table_id": spec["table_id"], "data_year": 2021, "fetched_at": now_iso(), "http_status": None,
            "sha256": new_sha, "bytes": os.path.getsize(dest), "is_estimated": False, "worker": WORKER,
            "notes": note})
    print(f"  {name}: registered as data/raw/{rel} ({os.path.getsize(dest) / 1e6:.1f} MB)")
    return True


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    replace = "--replace" in args
    paths = [a for a in args if a != "--replace"]
    if not paths:
        print(__doc__)
        return 2
    ok = sum(register(p, replace) for p in paths)
    return 0 if ok == len(paths) else 1


if __name__ == "__main__":
    sys.exit(main())
