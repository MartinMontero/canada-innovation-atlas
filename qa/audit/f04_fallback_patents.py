"""f04 - Re-audit R5/R6 (postal fallback) and patents_ip after them. No builder import.

Fallback: city votes recomputed from the CIPO party zips (split on '|', city field only) and grants.csv (city field
only); my own name folding (accents, case, punctuation; a name repeated twice kept once); the voted city matched to
the GAF census subdivision whose FULL folded name equals it (own csv read), with 2021 block population, CMA/CA and ER;
the postal district's resident CMA/ER shares from fsa_weights.json (read as data, reproduced in §17 d03). For every
'city' fallback FSA: my resolved place vs fsa_fallback.json. Also: Canada Post lettering for every placed and unplaced
FSA; the R5/R6 named cases.
Patents: CIPO 2017-2021 filings, fractional inventor counting, F10 + fallback; every unit vs patents.json; per 100k for
Toronto, Montréal and others; ranks among the 41 CMAs. No person names or street addresses are read into output.
Run:  .venv\\Scripts\\python -I qa\\audit\\f04_fallback_patents.py <repo root>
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
CIPO = os.path.join(ROOT, "data", "raw", "cipo")
out_lines = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    out_lines.append(s)


def fold(s, cut=True):
    s = (s or "").split(",")[0] if cut else (s or "")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().casefold()
    w = re.sub(r"[^a-z0-9]+", " ", s).split()
    if w and len(w) % 2 == 0 and w[: len(w) // 2] == w[len(w) // 2:]:
        w = w[: len(w) // 2]
    t = " ".join(w)
    if t and len(t) % 2 == 0 and t[: len(t) // 2] == t[len(t) // 2:]:
        t = t[: len(t) // 2]
    return t


POSTAL = re.compile(r"^([A-Z]\d[A-Z])\s?\d[A-Z]\d$")
VALID = re.compile(r"^[ABCEGHJKLMNPRSTVXY]\d[ABCEGHJKLMNPRSTVWXYZ]$")
PROV = {"A": "10", "B": "12", "C": "11", "E": "13", "G": "24", "H": "24", "J": "24", "K": "35", "L": "35", "M": "35",
        "N": "35", "P": "35", "R": "46", "S": "47", "T": "48", "V": "59", "Y": "60"}
OUTC = {"", "000", "996", "997", "998", "999"}
fw = json.load(open(os.path.join(ROOT, "data", "processed", "fsa", "fsa_weights.json"), encoding="utf-8"))
fb = json.load(open(os.path.join(ROOT, "data", "processed", "fsa", "fsa_fallback.json"), encoding="utf-8"))
fa = json.load(open(os.path.join(ROOT, "data", "processed", "fsa", "fsa_fallback_audit.json"), encoding="utf-8"))


def parts(name):
    with zipfile.ZipFile(os.path.join(CIPO, name)) as z, z.open(z.infolist()[0]) as fh:
        it = io.TextIOWrapper(fh, encoding="utf-8", newline="")
        head = next(it).rstrip("\r\n").split("|")
        for ln in it:
            row = ln.rstrip("\r\n").split("|")
            if len(row) == len(head):
                yield row


PARTY = ("PT_interested_party_1_to_2000000_2024-10-11.zip", "PT_interested_party_2000001_to_4000000_2024-10-11.zip")
votes = defaultdict(Counter)
for p in PARTY:
    for r in parts(p):
        if r[17] == "CA":
            m = POSTAL.match(r[16].strip().upper())
            if m and r[13] not in ("", "NULL"):
                votes[m.group(1)][fold(r[13])] += 1
csv.field_size_limit(10 ** 8)
with open(os.path.join(ROOT, "data", "raw", "open_canada", "432527ab-7aac-45b5-81d6-7597107a7013", "grants.csv"),
          encoding="utf-8-sig", newline="") as f:
    for r in csv.DictReader(f):
        m = POSTAL.match((r["recipient_postal_code"] or "").strip().upper())
        if m and (r["recipient_country"] or "CA") == "CA" and r["recipient_city"]:
            votes[m.group(1)][fold(r["recipient_city"])] += 1

gaf = defaultdict(lambda: defaultdict(int))  # (pr, folded full CSD name) -> {(cma, er): pop}
names = {}
with zipfile.ZipFile(os.path.join(ROOT, "data", "raw", "population", "2021_92-151_X.zip")) as z:
    for r in csv.DictReader(io.TextIOWrapper(z.open("2021_92-151_X.csv"), encoding="latin-1")):
        c = r["CMAUID_RMRIDU"].strip()
        k = (r["PRUID_PRIDU"], fold(r["CSDNAME_SDRNOM"], cut=False))
        gaf[k][(None if c in OUTC else c, r["ERUID_REIDU"])] += int(r["DBPOP2021_IDPOP2021"] or 0)
        names[c] = r["CMANAME_RMRNOM"]

# district residents
dist = defaultdict(lambda: [0.0, Counter(), Counter()])
for fsa, w in fw.items():
    for key in (fsa[:2], fsa[:1]):
        d = dist[key]
        d[0] += w["pop"]
        for u, s in w["cma"].items():
            d[1][u] += w["pop"] * s
        d[1][None] += w["pop"] * w["outside_cma"]
        for u, s in w["er"].items():
            d[2][u] += w["pop"] * s


def lives(fsa, place):
    d = dist.get(fsa[:2]) or dist.get(fsa[:1])
    if not d or not d[0]:
        return False
    return d[1][place[0]] / d[0] >= 0.05 and d[2][place[1]] / d[0] >= 0.05


def my_place(fsa):
    v = votes.get(fsa, Counter())
    n = sum(v.values())
    tally = Counter()
    for city, k in v.items():
        cands = set(gaf.get((PROV.get(fsa[0], "61" if fsa[0] == "X" else ""), city), {}))
        if fsa[0] == "X":
            cands |= set(gaf.get(("62", city), {}))
        if len(cands) > 1:
            cands = {p for p in cands if lives(fsa, p)}
        if len(cands) == 1:
            tally[next(iter(cands))] += k
    if not VALID.match(fsa):
        return None, "invalid lettering", n
    if n < 3:
        return None, "few records", n
    if not tally:
        return None, "no single CSD", n
    p, t = tally.most_common(1)[0]
    if t / n < 0.8:
        return None, f"agreement {t / n:.2f}", n
    if not lives(fsa, p):
        return None, "district residents elsewhere", n
    return p, f"agree {t / n:.2f}", n


say("## Fallback")
say(f"entries {len(fb)}: area {sum(v['basis'] == 'area' for v in fb.values())}, city {sum(v['basis'] == 'city' for v in fb.values())}; "
    f"unplaced {len(fa['unplaced'])}; overlap with F10 {sorted(set(fb) & set(fw))}")
say(f"placed FSAs with lettering Canada Post never uses: {sorted(f for f in fb if not VALID.match(f))}")
say(f"unplaced reasons: {dict(Counter(u['reason'] for u in fa['unplaced']))}")
agree = disagree = 0
rows = []
for fsa, v in sorted(fb.items()):
    if v["basis"] != "city":
        continue
    p, why, n = my_place(fsa)
    theirs = (next(iter(v["cma"]), None), next(iter(v["er"])))
    ok = p == theirs
    agree += ok
    disagree += not ok
    pops = {f"{c or 'out'} {names.get(c or '', '')[:14]}/{e}": q for (c, e), q in gaf.get((PROV.get(fsa[0], ''), v['city']), {}).items()}
    rows.append(f"  {fsa} n={n} city '{v['city']}' -> builder {theirs} | mine {p} ({why}) {'OK' if ok else 'DIFF'} | GAF {pops}")
say(f"city-placed FSAs: mine agrees with fsa_fallback.json on {agree}, differs on {disagree}")
for r in rows:
    say(r)
say("\n## Named R5/R6 cases")
for fsa in ("H4Y", "K2X", "L3J", "N8V", "P2C", "B7E", "H2F", "K7O", "M4U", "M5K", "M5L", "H4T"):
    inb = fb.get(fsa)
    un = next((u for u in fa["unplaced"] if u["fsa"] == fsa), None)
    p, why, n = my_place(fsa)
    say(f"  {fsa}: builder {({k: inb[k] for k in ('cma', 'er', 'basis') if k in inb} | {'city': inb.get('city')}) if inb else ('unplaced: ' + un['reason'] if un else 'not listed')} "
        f"| mine {p} ({why}, n={n}) | top votes {votes.get(fsa, Counter()).most_common(3)}")

# ------------------------------------------------------------------ patents
filed = set()
for part in ("PT_main_1_to_2000000_2024-10-11.zip", "PT_main_2000001_to_4000000_2024-10-11.zip"):
    for r in parts(part):
        if r[1][:4].isdigit() and 2017 <= int(r[1][:4]) <= 2021:
            filed.add(r[0])
inv, own, appl = defaultdict(list), defaultdict(set), defaultdict(set)
for part in PARTY:
    for r in parts(part):
        if r[0] not in filed:
            continue
        if r[3] == "INVT":
            inv[r[0]].append((r[17], r[16]))
        elif r[3] == "OWNR" and r[6] in ("NULL", ""):
            own[r[0]].add(r[17])
        elif r[3] == "APPL":
            appl[r[0]].add(r[17])
W = {**fb, **fw}
acc = {"cma": defaultdict(lambda: [0.0, 0.0]), "er": defaultdict(lambda: [0.0, 0.0])}
tot = loc = byfb = 0.0
for pn, people in inv.items():
    ca = [p for p in people if p[0] == "CA"]
    if not ca:
        continue
    ret = "CA" in (own.get(pn) or appl.get(pn) or set())
    frac = 1 / len(people)
    for _c, postal in ca:
        tot += frac
        m = POSTAL.match(postal.strip().upper())
        w = W.get(m.group(1)) if m else None
        if w is None:
            continue
        loc += frac
        byfb += frac * (m.group(1) in fb)
        for lvl in ("cma", "er"):
            for u, s in w[lvl].items():
                acc[lvl][u][0] += frac * s
                acc[lvl][u][1] += frac * s * ret
aud = json.load(open(os.path.join(ROOT, "data", "processed", "inputs", "patents_audit.json"), encoding="utf-8"))
say(f"\n## Patents\nCanadian-inventor fractions {tot:,.1f}; located {loc:,.1f} ({100 * loc / tot:.2f}%); by fallback {byfb:,.1f}")
say("patents_audit.json:", {k: aud.get(k) for k in ("fractions_located", "fractions_located_by_fallback", "located_share")})
stored = json.load(open(os.path.join(ROOT, "data", "processed", "inputs", "patents.json"), encoding="utf-8"))
mx = [0.0, 0.0]
for lvl in ("cma", "er"):
    for u in set(acc[lvl]) | set(stored[lvl]):
        p, r = acc[lvl].get(u, [0, 0])
        s = stored[lvl].get(u, {})
        mx[0] = max(mx[0], abs(s.get("patents_total", 0) - p))
        mx[1] = max(mx[1], abs((s.get("retained_share") or 0) - (r / p if p else 0)))
say(f"every unit vs patents.json: max |patents_total| {mx[0]:.4f}; max |retained_share| {mx[1]:.5f}")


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
reg = json.load(open(os.path.join(ROOT, "web", "public", "data", "regions.json"), encoding="utf-8"))
R = {lvl: {x["id"]: x for x in reg[lvl]} for lvl in ("cma", "er")}
cmas = [u for u, x in R["cma"].items() if x.get("cmatype") == "B"]
val = {u: 1e5 * acc["cma"].get(u, [0])[0] / 5 / P["cma"][u] for u in cmas}
rk = {u: i + 1 for i, u in enumerate(sorted(cmas, key=lambda u: -val[u]))}
say("per 100k per year, mine (rank of 41) / bundle; Canadian-owned share mine / bundle")
for lvl, ids in (("cma", ("535", "462", "505", "933", "825", "835", "541", "550", "421", "559")),
                 ("er", ("3530", "2440", "5920", "4830", "3570"))):
    for u in ids:
        p, r = acc[lvl].get(u, [0, 0])
        x = R[lvl][u]["metrics"]
        say(f"  {lvl} {u} {R[lvl][u]['name'][:28]}: {1e5 * p / 5 / P[lvl][u]:.2f}"
            f"{f' (rank {rk[u]})' if lvl == 'cma' else ''} / {x['patents_per_100k'].get('value')}; "
            f"owned {100 * r / p:.1f} / {x['ip_retention_pct'].get('value')}")
with open(os.path.join(ROOT, "qa", "audit", "f04_fallback_patents.out.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(out_lines) + "\n")
