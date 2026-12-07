"""e02 - Independent check of the zero-population FSA fallback (pipeline/builders/fsa_fallback.py, audit M1).

No builder import. Reads data/processed/fsa/fsa_fallback.json (the output under test) and checks it against:
  * city votes recomputed here from the CIPO party zips (split on '|') and Proactive Disclosure grants.csv
    (only city names are counted; no person names or street addresses are read or printed);
  * the 2021 Geographic Attribute File (92-151-X) read directly: every census subdivision whose name contains the
    voted city, with its 2021 block population, CMA/CA and ER, so a placement on a small namesake is visible;
  * equal-area (EPSG:3347) area shares for the polygon-based FSAs (processed boundaries, audited in §13-§15);
  * Canada Post FSA lettering: D, F, I, O, Q, U never appear in a postal code; W and Z are not first letters.
Run:  .venv\\Scripts\\python -I qa\\audit\\e02_fsa_fallback.py <repo root>
"""
import csv
import io
import json
import os
import re
import sys
import unicodedata
import zipfile
from collections import Counter, defaultdict

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
out_lines = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    out_lines.append(s)


def fold(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().casefold()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


POSTAL = re.compile(r"^([A-Z]\d[A-Z])\s?\d[A-Z]\d$")
BAD = set("DFIOQU")
fb = json.load(open(os.path.join(ROOT, "data", "processed", "fsa", "fsa_fallback.json"), encoding="utf-8"))
fw = json.load(open(os.path.join(ROOT, "data", "processed", "fsa", "fsa_weights.json"), encoding="utf-8"))
fa = json.load(open(os.path.join(ROOT, "data", "processed", "fsa", "fsa_fallback_audit.json"), encoding="utf-8"))
say(f"fallback entries {len(fb)}: area {sum(v['basis'] == 'area' for v in fb.values())}, "
    f"city {sum(v['basis'] == 'city' for v in fb.values())}; unplaced listed {len(fa['unplaced'])}")
say(f"fallback FSAs that also have an F10 weight (should be 0): {sorted(set(fb) & set(fw))}")

# ---------------------------------------------------------------- votes, recomputed
votes = defaultdict(Counter)
src = defaultdict(Counter)
for part in ("PT_interested_party_1_to_2000000_2024-10-11.zip", "PT_interested_party_2000001_to_4000000_2024-10-11.zip"):
    with zipfile.ZipFile(os.path.join(ROOT, "data", "raw", "cipo", part)) as z, z.open(z.infolist()[0]) as fh:
        it = io.TextIOWrapper(fh, encoding="utf-8", newline="")
        next(it)
        for ln in it:
            r = ln.rstrip("\r\n").split("|")
            if len(r) > 17 and r[17] == "CA":
                m = POSTAL.match(r[16].strip().upper())
                if m and r[13] not in ("", "NULL"):
                    votes[m.group(1)][fold(r[13])] += 1
                    src[m.group(1)]["cipo"] += 1
csv.field_size_limit(10 ** 8)
with open(os.path.join(ROOT, "data", "raw", "open_canada", "432527ab-7aac-45b5-81d6-7597107a7013", "grants.csv"),
          encoding="utf-8-sig", newline="") as f:
    for r in csv.DictReader(f):
        m = POSTAL.match((r["recipient_postal_code"] or "").strip().upper())
        if m and (r["recipient_country"] or "CA") == "CA" and r["recipient_city"]:
            votes[m.group(1)][fold(r["recipient_city"].split(",")[0])] += 1
            src[m.group(1)]["pd"] += 1

# ---------------------------------------------------------------- GAF census subdivisions
csd = {}
cmaname, ername = {}, {}
with zipfile.ZipFile(os.path.join(ROOT, "data", "raw", "population", "2021_92-151_X.zip")) as z:
    for r in csv.DictReader(io.TextIOWrapper(z.open("2021_92-151_X.csv"), encoding="latin-1")):
        u = r["CSDUID_SDRIDU"]
        if u not in csd:
            cma = r["CMAUID_RMRIDU"].strip()
            csd[u] = {"pr": r["PRUID_PRIDU"], "name": r["CSDNAME_SDRNOM"], "cma": None if cma in ("", "000", "996", "997", "998", "999") else cma,
                      "er": r["ERUID_REIDU"], "pop": 0}
            cmaname[cma] = r["CMANAME_RMRNOM"]
            ername[r["ERUID_REIDU"]] = r["ERNAME_RENOM"]
        try:
            csd[u]["pop"] += int(r["DBPOP2021_IDPOP2021"] or 0)
        except ValueError:
            pass
PROV = {"A": "10", "B": "12", "C": "11", "E": "13", "G": "24", "H": "24", "J": "24", "K": "35", "L": "35", "M": "35",
        "N": "35", "P": "35", "R": "46", "S": "47", "T": "48", "V": "59", "X": "61|62", "Y": "60"}


def candidates(fsa, city):
    prs = PROV.get(fsa[0], "").split("|")
    c = fold(city)
    out = []
    for u, x in csd.items():
        if x["pr"] in prs and re.search(r"\b" + re.escape(c) + r"\b", fold(x["name"])):
            out.append((x["pop"], x["name"], x["cma"], x["er"]))
    return sorted(out, reverse=True)


say("\n## Every city-placed FSA: votes recomputed, placement, and the GAF subdivisions whose name contains the city")
say("fsa | records cipo/pd | my top city (share) | builder city | placed CMA / ER | invalid letters | largest namesakes (pop, CSD, CMA, ER)")
issues = []
for fsa, v in sorted(fb.items()):
    if v["basis"] != "city":
        continue
    n = sum(votes[fsa].values())
    top, k = votes[fsa].most_common(1)[0] if n else ("", 0)
    cma = next(iter(v["cma"]), None)
    er = next(iter(v["er"]))
    cands = candidates(fsa, v["city"])
    bad = (set(fsa) & BAD) or (fsa[0] in "WZ")
    flag = []
    if bad:
        flag.append("invalid FSA lettering")
    if cands and (cands[0][2], cands[0][3]) != (cma, er):
        flag.append(f"largest namesake is elsewhere: {cands[0][1]} ({cmaname.get(cands[0][2] or '000', '-')}, "
                    f"{ername.get(cands[0][3])}, pop {cands[0][0]:,})")
    if fold(top) != v["city"] and not (fold(top).replace(" ", "") == v["city"].replace(" ", "")):
        flag.append(f"my top city {top!r} differs")
    say(f"{fsa} | {src[fsa]['cipo']}/{src[fsa]['pd']} | {top} ({k}/{n}) | {v['city']} | "
        f"{cmaname.get(cma, '-') if cma else 'outside CMA'} / {ername.get(er)} | {'yes' if bad else ''} | "
        f"{[(p, nm, c, e) for p, nm, c, e in cands[:3]]}")
    if flag:
        issues.append((fsa, flag))
say("\n## Flags")
for fsa, fl in issues:
    say(f"  {fsa}: {'; '.join(fl)}")
bad_all = sorted(f for f in fb if (set(f) & BAD) or f[0] in "WZ")
say(f"\nFSAs with lettering Canada Post never uses, placed anyway: {len(bad_all)}: {bad_all}")

# ---------------------------------------------------------------- named FSAs
say("\n## FSAs named in the brief")
for f in ("M5K", "M5X", "M5L", "M7A", "H4Z", "H4T", "V7X", "V7Y", "L4V", "M5W", "H5A", "H5B"):
    v = fb.get(f)
    say(f"  {f}: {'not in fallback' if v is None else {k: v[k] for k in ('basis', 'cma', 'er') }} "
        f"top votes {votes[f].most_common(3)}")

# ---------------------------------------------------------------- area-based, equal-area recompute
from pyproj import Transformer  # noqa: E402
from shapely.geometry import shape  # noqa: E402
from shapely.ops import transform  # noqa: E402

tr = Transformer.from_crs("EPSG:4326", "EPSG:3347", always_xy=True).transform
B = os.path.join(ROOT, "data", "processed", "boundaries")


def feats(name, key):
    return [(f["properties"][key], shape(f["geometry"])) for f in json.load(open(os.path.join(B, name), encoding="utf-8"))["features"]]


fsa_poly = {k: g for k, g in feats("fsa_2021.geojson", "CFSAUID")}
cmas, ers = feats("cma_ca_2021.geojson", "CMAUID"), feats("er_2021.geojson", "ERUID")
say("\n## Area-based FSAs (EPSG:3347 equal-area shares, own code)")
for f, v in fb.items():
    if v["basis"] != "area":
        continue
    g = transform(tr, fsa_poly[f])
    sh = {}
    for lvl, lay in (("cma", cmas), ("er", ers)):
        sh[lvl] = {k: round(transform(tr, p).intersection(g).area / g.area, 4) for k, p in lay
                   if p.bounds[0] <= fsa_poly[f].bounds[2] and p.bounds[2] >= fsa_poly[f].bounds[0]
                   and p.bounds[1] <= fsa_poly[f].bounds[3] and p.bounds[3] >= fsa_poly[f].bounds[1]
                   and p.intersects(fsa_poly[f])}
    say(f"  {f}: mine {sh} builder {{'cma': {v['cma']}, 'er': {v['er']}}}")

# ---------------------------------------------------------------- unplaced, biggest
say("\n## Largest unplaced FSAs (records) with my top 3 cities and whether they share one CMA")
for x in sorted(fa["unplaced"], key=lambda x: -x["records"])[:15]:
    f = x["fsa"]
    tops = votes[f].most_common(3)
    say(f"  {f} {x['records']} {x['reason']}: {tops}")

with open(os.path.join(ROOT, "qa", "audit", "e02_fsa_fallback.out.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(out_lines) + "\n")
