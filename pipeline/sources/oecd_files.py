"""Worker D: register OECD patent database archives that the owner downloaded in a browser.

The owner requested access through OECD's form (2026-12-06). Its file list ("OECD Patent Databases - August 2026",
PDF) links each archive under BASE. With the project's client the server answers HTTP 403 for every .7z archive
(data/ISSUES.md, 2026-12-07), so the owner downloads them in a browser and this script registers them.

Each archive is checked (7z signature, start and end header CRC-32s: a truncated download fails) before it is copied
to data/raw/oecd/<database>/ and recorded in data/manifest.json with the citation OECD asks for. A different file
never silently replaces one already registered: pass --replace, and the change is recorded.

Usage:  .venv\\Scripts\\python -m pipeline.sources.oecd_files [--replace] <file> [<file> ...]
"""
import os
import shutil
import sys

from pipeline.builders.preservation import check_7z
from pipeline.sources.fetch import RAW, log_issue, now_iso, record, sha256_file

WORKER = "D"
BASE = "https://webfs-sti.oecd.org/files/STI-PIE/IP_DATA/2026_2/"
EDITION = "2026-08"
# Folder on the OECD server, citation OECD asks for, and the archives its file list names (August 2026 edition).
DATABASES = {
    "OECD_TPF_202608": ("OECD Triadic Patent Families database, August 2026", [
        "Applicants", "Core", "CPC", "EPO", "Inventors", "IPC", "JPO", "PCT", "Priority", "USPTO"], "202608_TPF_"),
    "OECD_Citations_202608": ("OECD Citations database, August 2026", [
        "EPO_CIT_COUNTS", "EPO_CITATIONS", "EPO_Equivalent", "EPO_NPL_CITATIONS", "PCT_CITATIONS", "PCT_Equivalent",
        "PCT_NPL_CITATIONS", "USPTO_CIT_COUNTS", "USPTO_CITATIONS_1", "USPTO_CITATIONS_2", "USPTO_CITATIONS_3",
        "USPTO_CITATIONS_4", "USPTO_CITATIONS_5", "USPTO_Equivalent", "USPTO_NPL_Citations_1",
        "USPTO_NPL_Citations_2"], "202608_"),
    "OECD_HAN_202608": ("OECD HAN database, August 2026", [
        "HAN_NAMES", "HAN_PATENTS", "HAN_PERSON", "HARM_NAMES"], "202608_"),
    "OECD_Quality_202608": ("OECD Patent Quality Indicators database, August 2026", [
        "OECD_PATENT_QUALITY_EPO", "OECD_PATENT_QUALITY_USPTO"], "202608_"),
    "OECD_REGPAT_202608": ("OECD, REGPAT database, August 2026", [
        "CPC_Classes", "EPO_App_reg", "EPO_Inv_reg", "EPO_IPC", "EPO_PCT", "PCT_App_reg", "PCT_Inv_reg", "PCT_IPC"],
        "202608_"),
}
FILES = {f"{prefix}{stem}.7z": (folder, cite)
         for folder, (cite, stems, prefix) in DATABASES.items() for stem in stems}
# REGPAT's region lists (pipe-separated text, same folder). The server answers 403 to scripts for the US list.
REGION_LISTS = ("REGPAT_REGIONS.txt", "REGPAT_REGIONS_US.TXT")
REGION_HEADER = ['"ctry_code"', '"reg_code"', '"reg_label"']
FILES.update({n: ("OECD_REGPAT_202608", DATABASES["OECD_REGPAT_202608"][0]) for n in REGION_LISTS})


def check_region_list(path: str) -> str:
    """Pipe-separated UTF-8 text whose header starts ctry_code|reg_code|reg_label and whose rows all have the header's width.

    Flags text that was decoded as Windows-1252 and saved again as UTF-8 ("Ã±" for "ñ"), which a browser's
    "save page" can produce; the copy is kept as it is and the note says so."""
    with open(path, "rb") as f:
        raw = f.read()
    bom = raw.startswith(b"\xef\xbb\xbf")
    lines = raw.decode("utf-8-sig", errors="strict").splitlines()
    head = lines[0].split("|") if lines else []
    if head[:3] != REGION_HEADER:
        raise ValueError(f"unexpected header {lines[0][:80] if lines else '(empty)'!r}")
    width = [i + 2 for i, line in enumerate(lines[1:]) if line.count("|") != len(head) - 1]
    if width:
        raise ValueError(f"{len(width)} rows without {len(head)} fields (first at line {width[0]})")
    mojibake = sum(1 for line in lines if "Ã" in line or "Â" in line)
    note = f"{len(lines) - 1} regions, {len(head)} fields" + (", UTF-8 byte-order mark" if bom else "")
    if mojibake:
        note += (f"; {mojibake} row(s) carry doubly encoded UTF-8 (Windows-1252 read back as UTF-8, e.g. 'Ã±' for "
                 f"'ñ'): repair names before display")
    return note


def register(src, replace=False):
    name = os.path.basename(src)
    if name not in FILES:
        print(f"  {name}: not a file in OECD's August 2026 file list")
        return False
    folder, cite = FILES[name]
    url = BASE + folder + "/" + name
    try:
        note = check_region_list(src) if name in REGION_LISTS else check_7z(src)
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        log_issue(WORKER, f"OECD {name}", url, f"owner download rejected: {exc}")
        print(f"  {name}: REJECTED ({exc})")
        return False
    rel = f"oecd/{folder}/{name}"
    dest = os.path.join(RAW, rel)
    new_sha = sha256_file(src)
    notes = (f"Cite as: {cite}. Spring 2026 EPO PATSTAT. Downloaded by the owner in a browser after OECD's access "
             f"form (the server answers 403 to the project's client); {note}")
    if os.path.exists(dest):
        old_sha = sha256_file(dest)
        if old_sha == new_sha:
            print(f"  {name}: already registered (sha256 {new_sha[:12]})")
        elif not replace:
            print(f"  {name}: a different copy is already registered; pass --replace to swap it")
            return False
        else:
            notes += f"; replaced an earlier copy with sha256 {old_sha}"
    if not os.path.exists(dest) or sha256_file(dest) != new_sha:
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.copyfile(src, dest)
    record({"local_path": "data/raw/" + rel, "source": "OECD STI Micro-data Lab", "source_url": url,
            "table_id": folder, "data_year": EDITION, "fetched_at": now_iso(), "http_status": None,
            "sha256": new_sha, "bytes": os.path.getsize(dest), "is_estimated": False, "worker": WORKER,
            "notes": notes})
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
    print(f"Worker D (OECD files): {ok}/{len(paths)} registered")
    return 0 if ok == len(paths) else 1


if __name__ == "__main__":
    sys.exit(main())
