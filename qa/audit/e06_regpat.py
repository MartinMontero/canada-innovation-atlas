"""e06 - Independent reproduction of the intl_patents layer (OECD REGPAT, August 2026). No builder import.

Streams the raw .7z archives with Windows' bsdtar (C:\\Windows\\System32\\tar.exe -xOf). Untrusted input: run with -I.
  * Inventor files: every line containing 'CA' is parsed with csv ('|', '"'); rows whose ctry_code is CA are kept
    (key, reg_code, reg_share, inv_share). Names, addresses, cities and postal codes are never kept or printed.
  * IPC files: priority year per key (first seen; conflicts counted).
  * Census-division weights rebuilt from the GAF's own CMAUID/ERUID codes and 2021 block populations, compared
    with data/processed/fsa/cd_weights.json (built from block points in polygons).
  * REGPAT_REGIONS.txt Canadian labels vs 2021 CD names (code vintage check).
  * Per 100k per year (population 2021, 17-10-0148/0150-01 read directly) for 6 CMAs and 3 ERs vs regions.json.
Run:  .venv\\Scripts\\python -I qa\\audit\\e06_regpat.py <repo root>
"""
import csv
import io
import json
import os
import subprocess
import sys
import zipfile
from collections import Counter, defaultdict

ROOT = os.path.abspath(sys.argv[1])
SRC = os.path.join(ROOT, "data", "raw", "oecd", "OECD_REGPAT_202608")
TAR = r"C:\Windows\System32\tar.exe"
out_lines = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    out_lines.append(s)


def stream(name):
    p = subprocess.Popen([TAR, "-xOf", os.path.join(SRC, name)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    for raw in p.stdout:
        yield raw.decode("utf-8", errors="replace")
    p.stdout.close()
    say(f"  {name}: reader exit {p.wait()}")


OFF = {"pct": ("202608_PCT_Inv_reg.7z", "202608_PCT_IPC.7z", "pct_nbr", range(2019, 2024)),
       "epo": ("202608_EPO_Inv_reg.7z", "202608_EPO_IPC.7z", "appln_id", range(2018, 2023))}

# ---------------------------------------------------------------- CD weights from GAF codes
cdpop = defaultdict(float)
cd_cma, cd_er = defaultdict(Counter), defaultdict(Counter)
cdname = {}
with zipfile.ZipFile(os.path.join(ROOT, "data", "raw", "population", "2021_92-151_X.zip")) as z:
    for r in csv.DictReader(io.TextIOWrapper(z.open("2021_92-151_X.csv"), encoding="latin-1")):
        try:
            p = int(r["DBPOP2021_IDPOP2021"])
        except ValueError:
            continue
        cd = r["CDUID_DRIDU"]
        cdname[cd] = r["CDNAME_DRNOM"]
        cdpop[cd] += p
        cma = r["CMAUID_RMRIDU"].strip()
        if cma not in ("", "000", "996", "997", "998", "999"):
            cd_cma[cd][cma] += p
        cd_er[cd][r["ERUID_REIDU"]] += p
mine_w = {cd: {"cma": {k: v / cdpop[cd] for k, v in cd_cma[cd].items()}, "er": {k: v / cdpop[cd] for k, v in cd_er[cd].items()}}
          for cd in cdpop if cdpop[cd] > 0}
cw = json.load(open(os.path.join(ROOT, "data", "processed", "fsa", "cd_weights.json"), encoding="utf-8"))
say(f"CDs: GAF {len(cdpop)} (populated {len(mine_w)}), cd_weights.json {len(cw)}; missing from cd_weights: "
    f"{sorted(set(mine_w) - set(cw))[:10]}")
dmax, worst = 0.0, None
for cd, w in mine_w.items():
    for lvl in ("cma", "er"):
        for k in set(w[lvl]) | set(cw.get(cd, {}).get(lvl, {})):
            d = abs(w[lvl].get(k, 0) - cw.get(cd, {}).get(lvl, {}).get(k, 0))
            if d > dmax:
                dmax, worst = d, (cd, lvl, k, round(w[lvl].get(k, 0), 4), cw.get(cd, {}).get(lvl, {}).get(k, 0))
say(f"max |share diff| GAF codes vs cd_weights.json: {dmax:.4f} at {worst}")
for cd in ("3520", "2466", "5915", "4806", "3506", "2423"):
    say(f"  {cd} {cdname.get(cd)}: mine cma {({k: round(v, 4) for k, v in mine_w[cd]['cma'].items()})} / "
        f"{cw[cd]['cma']}; er {({k: round(v, 4) for k, v in mine_w[cd]['er'].items()})} / {cw[cd]['er']}")

# ---------------------------------------------------------------- REGPAT region labels vs 2021 CD names
lab = {}
with open(os.path.join(SRC, "REGPAT_REGIONS.txt"), encoding="utf-8", errors="replace") as f:
    for r in csv.reader(f, delimiter="|", quotechar='"'):
        if r and r[0] == "CA" and len(r[1]) == 6:
            lab[r[1][2:]] = r[2]
say(f"REGPAT Canadian TL3 codes: {len(lab)}; not 2021 CDs: {sorted(set(lab) - set(cdname))}; 2021 CDs not in REGPAT: "
    f"{sorted(set(cdname) - set(lab))}")
say("  sample labels vs 2021 names:", [(c, lab[c], cdname.get(c)) for c in ("1001", "2466", "3520", "4806", "5915", "6106", "6204")
                                       if c in lab])

# ---------------------------------------------------------------- inventor rows and priority years
reg = json.load(open(os.path.join(ROOT, "web", "public", "data", "regions.json"), encoding="utf-8"))
R = {lvl: {x["id"]: x for x in reg[lvl]} for lvl in ("cma", "er")}


def pop(pid8, t, n):
    z = zipfile.ZipFile(os.path.join(ROOT, "data", "raw", "statcan", f"{pid8}-eng.zip"))
    name = [x for x in z.namelist() if not x.endswith("MetaData.csv")][0]
    out = {}
    for r in csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig")):
        if (r["REF_DATE"] == "2021" and r["DGUID"][4:9] in t and r["Gender"] == "Total - gender"
                and r["Age group"] == "All ages" and r["VALUE"]):
            out[r["DGUID"][-n:]] = float(r["VALUE"])
    return out


P = {"cma": pop("17100148", ("S0503", "S0504"), 3), "er": pop("17100150", ("S0500",), 4)}
for office, (inv, ipc, key, window) in OFF.items():
    say(f"\n## {office}")
    lines = stream(inv)
    head = next(csv.reader([next(lines).lstrip("\ufeff").rstrip("\r\n")], delimiter="|", quotechar='"'))
    ix = {c: head.index(c) for c in (key, "reg_code", "ctry_code", "reg_share", "inv_share")}
    rows, bad, unq = [], 0, 0
    for ln in lines:
        if "CA" not in ln:
            continue
        r = next(csv.reader([ln.rstrip("\r\n")], delimiter="|", quotechar='"'))
        if len(r) != len(head):
            bad += 1
            continue
        if r[ix["ctry_code"]] == "CA":
            if '"CA"' not in ln:
                unq += 1
            rows.append((r[ix[key]], r[ix["reg_code"]], float(r[ix["reg_share"]]), float(r[ix["inv_share"]])))
    say(f"  Canadian inventor rows {len(rows):,}; lines with 'CA' and a wrong column count {bad}; CA rows without a quoted "
        f"\"CA\" token (would escape a '\"CA\"' prefilter) {unq}")
    persum = defaultdict(float)
    for k, _r, rs, ish in rows:
        persum[k] += rs * ish
    say(f"  keys {len(persum):,}; keys whose Canadian fractions sum above 1.0001: {sum(v > 1.0001 for v in persum.values())}")
    wanted = set(persum)
    yr, conf = {}, 0
    it = stream(ipc)
    h = next(it).rstrip("\r\n").split("|")
    ki, yi = h.index(key), h.index("prio_year")
    for ln in it:
        r = ln.rstrip("\r\n").split("|")
        k = r[ki].strip('"')
        if k in wanted:
            y = int(r[yi].strip('"')) if r[yi].strip('"').isdigit() else None
            if k in yr and yr[k] != y:
                conf += 1
            yr.setdefault(k, y)
    by_year = Counter()
    cd_tot = defaultdict(float)
    a = Counter()
    for k, rc, rs, ish in rows:
        f = rs * ish
        y = yr.get(k)
        if y is None:
            a["no_year"] += f
            continue
        by_year[y] += f
        if y not in window:
            continue
        a["in_window"] += f
        if rc.startswith("CA") and rc[2:].isdigit() and len(rc) == 6:
            cd_tot[rc[2:]] += f
        else:
            a["not_regionalised:" + rc] += f
    say(f"  priority-year conflicts {conf}; fractions by priority year 2017+: "
        f"{ {y: round(v, 1) for y, v in sorted(by_year.items()) if y and y >= 2017} }")
    say(f"  window {window[0]}-{window[-1]}: {({k: round(v, 1) for k, v in a.items()})}; placed CDs {len(cd_tot)}; "
        f"placed {sum(cd_tot.values()):,.1f} ({100 * sum(cd_tot.values()) / a['in_window']:.2f}%)")
    stored_audit = json.load(open(os.path.join(ROOT, "data", "processed", "inputs", "regpat_audit.json"), encoding="utf-8"))[office]
    say(f"  regpat_audit.json: in_window {stored_audit['fractions_in_window']}, placed {stored_audit['fractions_placed']}, "
        f"not regionalised {stored_audit.get('fractions_not_regionalised')}")
    unit = {"builder": {"cma": defaultdict(float), "er": defaultdict(float)}, "gaf": {"cma": defaultdict(float), "er": defaultdict(float)}}
    for cd, f in cd_tot.items():
        for src, W in (("builder", cw), ("gaf", mine_w)):
            w = W.get(cd)
            if w is None:
                say(f"  CD {cd} has no {src} weight ({f:.1f} fractions)")
                continue
            for lvl in ("cma", "er"):
                for u, s in w[lvl].items():
                    unit[src][lvl][u] += f * s
    rp = json.load(open(os.path.join(ROOT, "data", "processed", "inputs", "regpat.json"), encoding="utf-8"))
    mx = max(abs(unit["builder"][lvl][u] - rp[lvl].get(u, {}).get(f"{office}_total", 0)) for lvl in ("cma", "er")
             for u in unit["builder"][lvl])
    say(f"  every unit vs regpat.json {office}_total (builder weights): max |diff| {mx:.3f}")
    n = len(window)
    for lvl, ids in (("cma", ("535", "462", "505", "933", "825", "541", "421", "550")), ("er", ("3530", "2440", "4830", "5920"))):
        for u in ids:
            v = round(1e5 * unit["builder"][lvl][u] / n / P[lvl][u], 2)
            g = round(1e5 * unit["gaf"][lvl][u] / n / P[lvl][u], 2)
            b = R[lvl][u]["metrics"].get(f"{office}_patents_per_100k", {})
            say(f"  {lvl} {u} {R[lvl][u]['name'][:26]}: mine {v} (GAF-code weights {g}) / bundle {b.get('value')} "
                f"[{b.get('status')}, {b.get('year')}]")
    smalls = sorted((unit["builder"]["cma"][x["id"]], x["name"], x["metrics"].get(f"{office}_patents_per_100k", {}).get("value"))
                    for x in reg["cma"] if x["metrics"].get(f"{office}_patents_per_100k", {}).get("status") == "ok")[:4]
    say(f"  smallest CMA/CA bases (window total, name, per100k): {[(round(a, 2), b, c) for a, b, c in smalls]}")

with open(os.path.join(ROOT, "qa", "audit", "e06_regpat.out.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(out_lines) + "\n")
