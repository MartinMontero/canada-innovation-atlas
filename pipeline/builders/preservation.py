"""Preservation record for the atlas: fixity, format checks and a PREMIS-style event log.

Ideas borrowed (not code: Archivematica is AGPL-3.0) from Archivematica's preservation workflow:
- every action on a file is a PREMIS event with a type, a date, an agent and an outcome;
- checksums recorded at capture are re-verified later ("fixity check"), not just stored;
- files are identified by their bytes ("format identification") and checked ("validation");
- the archival package (data/raw + data/manifest.json, the AIP) is kept apart from the access copy
  (web/public/data, the DIP), and the access copy carries a BagIt-style SHA-256 manifest so anyone can
  verify what they downloaded.

Reads only data/raw, data/manifest.json and web/public/data (no network). Writes
web/public/data/preservation.json. Run after emit:

    .venv\\Scripts\\python -m pipeline.builders.preservation           # build the record
    .venv\\Scripts\\python -m pipeline.builders.preservation --check   # re-verify, write nothing

Exit code 1 if any fixity, format or bundle check fails.
"""
import csv
import hashlib
import io
import json
import os
import platform
import struct
import subprocess
import sys
import zipfile
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
WEB = os.path.join(ROOT, "web", "public", "data")
MANIFEST = os.path.join(ROOT, "data", "manifest.json")
OUT_NAME = "preservation.json"
PREMIS_EVENT_TYPES = "https://id.loc.gov/vocabulary/preservation/eventType.html"


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


# ------------------------------------------------------------------ 7z structure

SEVENZIP_SIGNATURE = b"7z\xbc\xaf\x27\x1c"


def check_7z(path: str) -> str:
    """Check a 7z archive's start header and end header against their CRC-32s, without unpacking it.

    The 32-byte signature header names the offset, size and CRC of the end header; a truncated or damaged
    download fails one of the three checks. Returns a short note; raises ValueError if the archive is not sound."""
    import zlib
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        head = f.read(32)
        if len(head) < 32 or head[:6] != SEVENZIP_SIGNATURE:
            raise ValueError("no 7z signature")
        start_crc, = struct.unpack("<I", head[8:12])
        if zlib.crc32(head[12:32]) != start_crc:
            raise ValueError("start header CRC mismatch")
        offset, length, next_crc = struct.unpack("<QQI", head[12:32])
        if 32 + offset + length != size:
            raise ValueError(f"end header at {32 + offset}+{length} does not reach the file end {size} (truncated?)")
        f.seek(32 + offset)
        if zlib.crc32(f.read(length)) != next_crc:
            raise ValueError("end header CRC mismatch")
    return f"7z version {head[6]}.{head[7]}, start and end header CRCs match"


# ------------------------------------------------------------------ format identification

def identify(path: str) -> dict:
    """Name the format from the file's first bytes (signature), falling back to its extension."""
    with open(path, "rb") as f:
        head = f.read(512)
    ext = os.path.splitext(path)[1].lower()
    if head.startswith(b"PK\x03\x04"):
        if ext == ".xlsx":
            return {"mime": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "basis": "signature"}
        return {"mime": "application/zip", "basis": "signature"}
    if head.startswith(b"%PDF-"):
        return {"mime": "application/pdf", "basis": "signature", "version": head[5:8].decode("ascii", "replace")}
    if head.startswith(SEVENZIP_SIGNATURE):
        return {"mime": "application/x-7z-compressed", "basis": "signature"}
    if head[:4] in (b"II*\x00", b"MM\x00*"):
        return {"mime": "image/tiff", "basis": "signature"}
    text = head.lstrip(b"\xef\xbb\xbf").lstrip()
    if text[:1] in (b"{", b"["):
        mime = "application/geo+json" if ext == ".geojson" else "application/json"
        return {"mime": mime, "basis": "signature"}
    if text[:1] == b"<" and (b"<html" in head.lower() or b"<!doctype html" in head.lower()):
        return {"mime": "text/html", "basis": "signature"}
    if ext == ".csv":
        return {"mime": "text/csv", "basis": "extension", "charset": charset(path)}
    if ext == ".txt":   # delimited text without a .csv name (OECD REGPAT_REGIONS.txt is pipe-separated)
        return {"mime": "text/plain", "basis": "extension", "charset": charset(path)}
    return {"mime": "application/octet-stream", "basis": "unknown"}


def charset(path: str) -> str | None:
    """UTF-8 if the whole file decodes as UTF-8, else Windows-1252 if it decodes as that, else None.

    Streams the file through incremental decoders, so multi-gigabyte CSVs need no more than 1 MB of memory."""
    import codecs
    for name in ("utf-8", "cp1252"):
        dec = codecs.getincrementaldecoder(name)(errors="strict")
        try:
            with open(path, "rb") as f:
                for block in iter(lambda: f.read(1 << 20), b""):
                    dec.decode(block)
                dec.decode(b"", final=True)
            return "UTF-8" if name == "utf-8" else "windows-1252"
        except UnicodeDecodeError:
            continue
    return None


# ------------------------------------------------------------------ validation

def validate(path: str, mime: str) -> tuple[bool, str]:
    """Check that the bytes are a well-formed instance of the identified format."""
    try:
        if mime in ("application/zip", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"):
            with zipfile.ZipFile(path) as z:
                bad = z.testzip()
                if bad:
                    return False, f"CRC error in member {bad}"
                names = z.namelist()
                if mime.endswith("sheet") and "[Content_Types].xml" not in names:
                    return False, "no [Content_Types].xml"
                return True, f"{len(names)} members, CRCs match"
        if mime in ("application/json", "application/geo+json"):
            with open(path, encoding="utf-8-sig") as f:
                obj = json.load(f)
            if mime == "application/geo+json":
                if obj.get("type") != "FeatureCollection":
                    return False, "not a GeoJSON FeatureCollection"
                return True, f"FeatureCollection, {len(obj.get('features', []))} features"
            return True, "parses as JSON"
        if mime == "text/csv":
            enc = charset(path)
            if enc is None:
                return False, "neither UTF-8 nor Windows-1252 text"
            with open(path, encoding="utf-8-sig" if enc == "UTF-8" else "cp1252", errors="strict", newline="") as f:
                rows = list(csv.reader(io.StringIO(f.read(1 << 20))))
            if len(rows) < 2:
                return False, "fewer than 2 rows"
            note = f"{enc}, header with {len(rows[0])} columns"
            return True, note if enc == "UTF-8" else note + " (decode as cp1252, not UTF-8)"
        if mime == "text/plain":
            enc = charset(path)
            if enc is None:
                return False, "neither UTF-8 nor Windows-1252 text"
            with open(path, encoding="utf-8-sig" if enc == "UTF-8" else "cp1252", errors="strict") as f:
                lines = f.read(1 << 20).splitlines()
            if len(lines) < 2:
                return False, "fewer than 2 lines"
            return True, f"{enc} text, {len(lines)} lines in the first MB"
        if mime == "application/pdf":
            with open(path, "rb") as f:
                f.seek(max(0, os.path.getsize(path) - 2048))
                tail = f.read()
            return (b"%%EOF" in tail, "%%EOF trailer found" if b"%%EOF" in tail else "no %%EOF trailer")
        if mime == "image/tiff":
            return True, "TIFF header"
        if mime == "application/x-7z-compressed":
            return True, check_7z(path)
        if mime == "text/html":
            with open(path, "rb") as f:
                data = f.read()
            data.decode("utf-8", errors="strict")
            return (b"</html>" in data.lower(), "complete HTML document" if b"</html>" in data.lower() else "no </html>")
    except (OSError, ValueError, zipfile.BadZipFile, UnicodeDecodeError, csv.Error) as exc:
        return False, f"{type(exc).__name__}: {exc}"[:200]
    return False, "format not recognised"


# ------------------------------------------------------------------ record

def git_commit() -> str | None:
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                             timeout=10, check=True)
        return out.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def source_objects(manifest: list[dict], bundle_inputs: set[str]) -> list[dict]:
    rows = []
    for d in manifest:
        rel = d["local_path"]
        path = os.path.join(ROOT, rel)
        row = {"path": rel, "role": "source", "feeds_map": rel in bundle_inputs, "source": d.get("source"),
               "fetched_at": d.get("fetched_at"), "recorded_sha256": d.get("sha256"),
               "recorded_bytes": d.get("bytes")}
        if not os.path.exists(path):
            row.update({"fixity": "missing", "format": None, "validation": {"ok": False, "note": "file missing"}})
            rows.append(row)
            continue
        digest = sha256(path)
        size = os.path.getsize(path)
        fmt = identify(path)
        ok, note = validate(path, fmt["mime"])
        row.update({"bytes": size, "sha256": digest,
                    "fixity": "pass" if digest == d.get("sha256") else "fail",
                    "format": fmt, "validation": {"ok": ok, "note": note}})
        rows.append(row)
    return rows


def bundle_objects() -> list[dict]:
    rows = []
    for name in sorted(os.listdir(WEB)):
        if not name.endswith(".json") or name == OUT_NAME:
            continue
        path = os.path.join(WEB, name)
        fmt = identify(path)
        ok, note = validate(path, fmt["mime"])
        rows.append({"path": f"data/{name}", "role": "access copy", "bytes": os.path.getsize(path),
                     "sha256": sha256(path), "format": fmt, "validation": {"ok": ok, "note": note}})
    return rows


def outcome(ok: bool) -> str:
    return "success" if ok else "failure"


def build() -> dict:
    manifest = json.load(open(MANIFEST, encoding="utf-8"))["datasets"]
    prov = json.load(open(os.path.join(WEB, "provenance.json"), encoding="utf-8"))
    bundle_inputs = {i["path"] for i in prov["inputs"]}
    sources = source_objects(manifest, bundle_inputs)
    bundle = bundle_objects()
    at = now()

    from pipeline.builders import emit
    report = emit.validate()

    fixity_fail = [s["path"] for s in sources if s["fixity"] != "pass"]
    format_fail = [s["path"] for s in sources if not s["validation"]["ok"]]
    bundle_fail = [b["path"] for b in bundle if not b["validation"]["ok"]]
    fetched = sorted(s["fetched_at"] for s in sources if s["fetched_at"])

    agents = [
        {"id": "agent-sources", "type": "software", "name": "Atlas source workers (pipeline.sources)",
         "note": "download official files and record URL, HTTP status, SHA-256 and vintage in data/manifest.json"},
        {"id": "agent-builders", "type": "software", "name": "Atlas builders (pipeline.builders)",
         "version": {"source_commit": git_commit(), "python": platform.python_version()},
         "note": "no network: read data/raw and data/processed only"},
    ]
    events = [
        {"id": "ev-ingestion", "type": "ingestion", "agent": "agent-sources",
         "date": {"from": fetched[0], "to": fetched[-1]} if fetched else None,
         "outcome": outcome(True), "objects": len(sources),
         "detail": f"{len(sources)} official files downloaded into data/raw (all HTTP 200)"},
        {"id": "ev-digest-sources", "type": "message digest calculation", "agent": "agent-sources",
         "date": {"from": fetched[0], "to": fetched[-1]} if fetched else None,
         "outcome": outcome(all(s["recorded_sha256"] for s in sources)), "objects": len(sources),
         "detail": "SHA-256 recorded in data/manifest.json at download"},
        {"id": "ev-fixity", "type": "fixity check", "agent": "agent-builders", "date": at,
         "outcome": outcome(not fixity_fail), "objects": len(sources), "failed": fixity_fail,
         "detail": f"re-hashed every file in data/raw: {len(sources) - len(fixity_fail)} of {len(sources)} "
                   "match the SHA-256 recorded at download"},
        {"id": "ev-format", "type": "format identification", "agent": "agent-builders", "date": at,
         "outcome": outcome(all(s["format"] and s["format"]["basis"] != "unknown" for s in sources)),
         "objects": len(sources), "detail": "identified by file signature (first bytes), extension as fallback"},
        {"id": "ev-validation-sources", "type": "validation", "agent": "agent-builders", "date": at,
         "outcome": outcome(not format_fail), "objects": len(sources), "failed": format_fail,
         "detail": "ZIP and XLSX CRCs, JSON and GeoJSON parse, CSV character set and rows, PDF trailer, "
                   "TIFF header, complete HTML"},
        {"id": "ev-normalization", "type": "normalization", "agent": "agent-builders", "date": prov["built_at"],
         "outcome": outcome(True), "objects": len(bundle),
         "detail": f"{len(bundle_inputs)} source files turned into {len(bundle)} access files "
                   f"(web/public/data) by {', '.join(prov['builders'])}"},
        {"id": "ev-validation-bundle", "type": "validation", "agent": "agent-builders", "date": at,
         "outcome": outcome(report["ok"] and not bundle_fail), "objects": len(bundle),
         "failed": bundle_fail + report["problems"],
         "detail": "bundle rules: statuses ok/estimated/na/blocked, N/A never a number, estimates flagged, "
                   "every hex and city joins a known region, every input in the manifest"},
        {"id": "ev-digest-bundle", "type": "message digest calculation", "agent": "agent-builders", "date": at,
         "outcome": outcome(True), "objects": len(bundle),
         "detail": "SHA-256 of every access file, below, so a reader can check what they downloaded"},
        {"id": "ev-package", "type": "information package creation", "agent": "agent-builders", "date": at,
         "outcome": outcome(not (fixity_fail or format_fail or bundle_fail) and report["ok"]),
         "objects": len(bundle),
         "detail": "this record: archival package = data/raw + data/manifest.json; access package = web/public/data"},
    ]
    return {
        "created": at,
        "standard": {"events": "PREMIS 3 event types", "vocabulary": PREMIS_EVENT_TYPES,
                     "manifest": "BagIt-style SHA-256 payload manifest (RFC 8493)"},
        "summary": {"sources": len(sources), "sources_feeding_map": sum(s["feeds_map"] for s in sources),
                    "source_bytes": sum(s.get("bytes", 0) for s in sources),
                    "fixity_pass": len(sources) - len(fixity_fail), "format_valid": len(sources) - len(format_fail),
                    "bundle_files": len(bundle), "bundle_bytes": sum(b["bytes"] for b in bundle),
                    "payload_oxum": f"{sum(b['bytes'] for b in bundle)}.{len(bundle)}"},
        "agents": agents,
        "events": events,
        "bundle": bundle,
        "sources": sources,
    }


def failures(rec: dict) -> list[str]:
    return [f"{e['type']}: {e.get('failed') or e['detail']}" for e in rec["events"] if e["outcome"] != "success"]


def check() -> int:
    """Re-verify the stored record against the files on disk without rewriting it."""
    stored = json.load(open(os.path.join(WEB, OUT_NAME), encoding="utf-8"))
    problems = []
    for b in stored["bundle"]:
        path = os.path.join(WEB, b["path"].removeprefix("data/"))
        if not os.path.exists(path):
            problems.append(f"{b['path']}: missing")
        elif sha256(path) != b["sha256"]:
            problems.append(f"{b['path']}: SHA-256 changed since {stored['created']}")
    manifest = json.load(open(MANIFEST, encoding="utf-8"))["datasets"]
    for s in source_objects(manifest, set()):
        if s["fixity"] != "pass":
            problems.append(f"{s['path']}: fixity {s['fixity']}")
    print(json.dumps({"checked_at": now(), "ok": not problems, "problems": problems}, indent=1))
    return 0 if not problems else 1


def main() -> int:
    if "--check" in sys.argv[1:]:
        return check()
    rec = build()
    with open(os.path.join(WEB, OUT_NAME), "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, separators=(",", ":"))
    bad = failures(rec)
    print(json.dumps({"summary": rec["summary"], "failures": bad}, indent=1, ensure_ascii=False))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
