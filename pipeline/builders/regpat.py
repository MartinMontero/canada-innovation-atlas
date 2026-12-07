"""International patent applications by inventor region, from OECD REGPAT (August 2026 edition), no network.

  pct   PCT international applications, priority years 2019-2023
  epo   EPO applications, priority years 2018-2022

The windows end at the last complete priority year in this edition: Canadian PCT counts hold near 3,200-3,400
a year through 2023 and halve in 2024; EPO counts fall by half in 2023 (publication lags, measured 2026-12-07).

Counting follows REGPAT's own fractions: each application is 1, split among its inventors (inv_share) and an
inventor's part among regions (reg_share). Canadian inventors are placed in census divisions (reg_code CAxxxx =
CDUID); a division's count is spread over CMAs/CAs and economic regions by where its 2021 population lives
(data/processed/fsa/cd_weights.json, the same block points as the postal-area weights, F10). Inventors REGPAT
could not regionalise (CAZZZ) are counted in the audit, not placed. Results are annual means.

Two stages. The archives are about 2 GB of text each, so stage 1 streams each one once through the system's
7z reader (7z, 7za or bsdtar; Windows' own tar.exe is bsdtar) and keeps only Canadian inventor rows, without
names or addresses: application key, region, shares and priority year. That extract is cached in
data/processed/regpat/ (git-ignored), keyed by the archives' SHA-256, so stage 2 reruns in seconds.

Writes data/processed/inputs/regpat.json and regpat_audit.json. Inventor names and addresses are never stored.

Usage:  .venv\\Scripts\\python -m pipeline.builders.regpat
"""
import csv
import json
import os
import re
import shutil
import subprocess
import sys
from collections import defaultdict

from pipeline.sources.fetch import sha256_file

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SRC = os.path.join(ROOT, "data", "raw", "oecd", "OECD_REGPAT_202608")
CACHE = os.path.join(ROOT, "data", "processed", "regpat")
OUT = os.path.join(ROOT, "data", "processed", "inputs")
CD_WEIGHTS = os.path.join(ROOT, "data", "processed", "fsa", "cd_weights.json")
SOURCE = "OECD, REGPAT database, August 2026"
CD = re.compile(r"^CA(\d{4})$")
# office: inventor archive, archive with priority years, key column joining them, priority-year window
OFFICES = {
    "pct": ("202608_PCT_Inv_reg.7z", "202608_PCT_IPC.7z", "pct_nbr", range(2019, 2024)),
    "epo": ("202608_EPO_Inv_reg.7z", "202608_EPO_IPC.7z", "appln_id", range(2018, 2023)),
}


def present() -> bool:
    return all(os.path.exists(os.path.join(SRC, f)) for inv, yrs, _k, _w in OFFICES.values() for f in (inv, yrs))


def reader_command(path):
    """A command that writes the archive's single member to stdout, or None if no 7z reader is installed."""
    for name in ("7z", "7za"):
        exe = shutil.which(name)
        if exe:
            return [exe, "x", "-so", path]
    candidates = [shutil.which("bsdtar"), shutil.which("tar")]
    if os.name == "nt":
        candidates.insert(0, os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "tar.exe"))
    for exe in filter(None, candidates):
        try:
            version = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=30).stdout
        except OSError:
            continue
        if "bsdtar" in version:
            return [exe, "-xOf", path]
    return None


def stream_lines(path):
    """Text lines of the archive's member. A reader that exits with an error (truncated archive) stops the build."""
    cmd = reader_command(path)
    if cmd is None:
        raise RuntimeError("no 7z reader found: install 7-Zip, or use bsdtar (Windows 10+ ships it as tar.exe)")
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for raw in p.stdout:
            yield raw.decode("utf-8", errors="replace")
    finally:
        p.stdout.close()
        err = p.stderr.read().decode("utf-8", errors="replace")
        if p.wait() != 0:
            raise RuntimeError(f"{os.path.basename(path)}: reader exited with {p.returncode}: {err.strip()[:300]}")


def parse(line):
    return next(csv.reader([line.rstrip("\r\n").lstrip("\ufeff")], delimiter="|", quotechar='"'))


def canadian_rows(lines, key):
    """(key, reg_code, reg_share, inv_share) for every inventor row whose ctry_code is CA. Names and addresses
    are read only to keep the columns aligned and are dropped here."""
    lines = iter(lines)
    head = parse(next(lines))
    ix = {c: head.index(c) for c in (key, "reg_code", "ctry_code", "reg_share", "inv_share")}
    malformed = 0
    for line in lines:
        if '"CA"' not in line:  # cheap prefilter; the parsed column decides
            continue
        r = parse(line)
        if len(r) != len(head):
            malformed += 1
            continue
        if r[ix["ctry_code"]] == "CA":
            yield r[ix[key]], r[ix["reg_code"]], float(r[ix["reg_share"]]), float(r[ix["inv_share"]])
    if malformed:
        raise ValueError(f"{malformed} Canadian-looking rows do not have the header's {len(head)} columns")


def priority_years(lines, key, wanted):
    """{key: priority year} for the keys in `wanted` (the IPC file repeats a key once per class)."""
    lines = iter(lines)
    head = parse(next(lines))
    k, y = head.index(key), head.index("prio_year")
    out, conflicts = {}, 0
    for line in lines:
        r = line.rstrip("\r\n").split("|")
        kk = r[k].strip('"')
        if kk not in wanted:
            continue
        year = int(r[y].strip('"')) if r[y].strip('"').isdigit() else None
        if kk in out and out[kk] != year:
            conflicts += 1
        out.setdefault(kk, year)
    return out, conflicts


def extract(office):
    """Stage 1, cached: Canadian inventor rows with priority years for one office."""
    inv, yrs, key, _window = OFFICES[office]
    inv_path, yrs_path = os.path.join(SRC, inv), os.path.join(SRC, yrs)
    shas = {inv: sha256_file(inv_path), yrs: sha256_file(yrs_path)}
    cache = os.path.join(CACHE, f"ca_{office}.json")
    if os.path.exists(cache):
        c = json.load(open(cache, encoding="utf-8"))
        if c.get("sha256") == shas:
            return c
    print(f"  {office}: streaming {inv} (about 2 GB of text; a few minutes)")
    rows = list(canadian_rows(stream_lines(inv_path), key))
    print(f"  {office}: {len(rows)} Canadian inventor rows; reading priority years from {yrs}")
    years, conflicts = priority_years(stream_lines(yrs_path), key, {r[0] for r in rows})
    c = {"sha256": shas, "conflicting_priority_years": conflicts,
         "rows": [[k, reg, rs, ish, years.get(k)] for k, reg, rs, ish in rows]}
    os.makedirs(CACHE, exist_ok=True)
    with open(cache, "w", encoding="utf-8") as f:
        json.dump(c, f, separators=(",", ":"))
    return c


def aggregate(rows, window, cd_weights):
    """Stage 2: fractional counts in the window -> {"cma": {uid: total}, "er": {uid: total}} plus an audit."""
    acc = {"cma": defaultdict(float), "er": defaultdict(float)}
    audit = defaultdict(float)
    by_year = defaultdict(float)
    for _key, reg, reg_share, inv_share, year in rows:
        frac = reg_share * inv_share
        if year is None:
            audit["fractions_without_priority_year"] += frac
            continue
        by_year[year] += frac
        if year not in window:
            continue
        audit["fractions_in_window"] += frac
        m = CD.match(reg)
        w = cd_weights.get(m.group(1)) if m else None
        if w is None:
            audit["fractions_not_regionalised" if reg.endswith("ZZZ") else "fractions_unknown_division"] += frac
            continue
        audit["fractions_placed"] += frac
        audit["fractions_outside_cma"] += frac * w["outside_cma"]
        for lvl in ("cma", "er"):
            for uid, share in w[lvl].items():
                acc[lvl][uid] += frac * share
    audit = {k: round(v, 1) for k, v in sorted(audit.items())}
    audit["placed_share"] = round(audit.get("fractions_placed", 0) / audit["fractions_in_window"], 4) \
        if audit.get("fractions_in_window") else None
    audit["canada_by_priority_year"] = {str(y): round(v, 1) for y, v in sorted(by_year.items()) if y >= 2010}
    return acc, audit


def build():
    cd_weights = json.load(open(CD_WEIGHTS, encoding="utf-8"))
    out = {"cma": defaultdict(dict), "er": defaultdict(dict)}
    audit = {"source": SOURCE, "cd_weights": "data/processed/fsa/cd_weights.json"}
    for office, (inv, _yrs, _key, window) in OFFICES.items():
        c = extract(office)
        acc, a = aggregate(c["rows"], window, cd_weights)
        a["conflicting_priority_years"] = c["conflicting_priority_years"]
        a["window"] = f"{window[0]}-{window[-1]}"
        audit[office] = a
        n = len(window)
        label = "PCT international applications" if office == "pct" else "EPO applications"
        note = (f"{label}, priority years {window[0]}-{window[-1]}, fractional by inventor (REGPAT inv_share x "
                f"reg_share), inventors placed by census division and spread by 2021 population (F10); annual mean")
        for lvl in acc:
            for uid, total in acc[lvl].items():
                out[lvl][uid].update({f"{office}_per_year": round(total / n, 3), f"{office}_total": round(total, 3),
                                      f"{office}_year": f"{window[0]}-{window[-1]}", f"{office}_note": note})
    for lvl in out:
        for v in out[lvl].values():
            v["source"] = SOURCE
    return {lvl: dict(sorted(d.items())) for lvl, d in out.items()}, audit


def main() -> int:
    if not present():
        print("regpat: OECD REGPAT archives not registered (pipeline.sources.oecd_files); skipped")
        return 0
    out, audit = build()
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "regpat.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    with open(os.path.join(OUT, "regpat_audit.json"), "w", encoding="utf-8") as f:
        json.dump(audit, f, indent=1)
    print(json.dumps(audit, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
