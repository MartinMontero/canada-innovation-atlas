"""f05 - innovation_chain after R1/R5/R6 (re-audit round 3), adapted from e05: no builder import.

1. Large-employer locations (100+ employees) excluding NAICS 61/62/91, read from 33-10-1176-01 directly, per 10k
   (population 2025 from 17-10-0148-01 directly), vs regions.json for every CMA.
2. Own mid-rank percentiles, stage means and Track 1 rules (leakage NOT assessable, M3) from regions.json -> every
   CMA and ER vs scores.json.
3. The 7 diagnoses audit M7 named, and every Track 1 label that changed vs origin/main's scores.json
   (read from a file the caller exported with `git show`, passed as argv[2]).
Round 3 adds: patents-stage scores and stage inputs for 6 CMAs and 3 ERs, and labels vs origin/main (the §18 outputs
were never committed: scores.json last changed in e5b6a4e before f544923, so origin/main is the comparison base).
Run:  .venv\\Scripts\\python -I qa\\audit\\f05_chain.py <repo root> <origin_main_scores.json>
"""
import csv
import io
import json
import os
import sys
import zipfile
from collections import Counter, defaultdict

ROOT = os.path.abspath(sys.argv[1])
OLD = sys.argv[2]
out_lines = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    out_lines.append(s)


BIG = ("100 to 199 employees", "200 to 499 employees", "500 plus employees")
PUB = ("Educational services [61]", "Health care and social assistance [62]", "Public administration [91]")
z = zipfile.ZipFile(os.path.join(ROOT, "data", "raw", "statcan", "33101176-eng.zip"))
name = [n for n in z.namelist() if not n.endswith("MetaData.csv")][0]
tot, pub = defaultdict(float), defaultdict(float)
seen_naics = set()
for r in csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig")):
    if r["DGUID"][4:9] != "S0503" or r["Employment size"] not in BIG or not r["VALUE"]:
        continue
    k = r["North American Industry Classification System (NAICS)"]
    seen_naics.add(k)
    if k == "Total, all industries [1]":
        tot[r["DGUID"][-3:]] += float(r["VALUE"])
    elif k in PUB:
        pub[r["DGUID"][-3:]] += float(r["VALUE"])
say("public-sector labels present in the table:", [p for p in PUB if p in seen_naics])

z2 = zipfile.ZipFile(os.path.join(ROOT, "data", "raw", "statcan", "17100148-eng.zip"))
n2 = [n for n in z2.namelist() if not n.endswith("MetaData.csv")][0]
p25 = {}
for r in csv.DictReader(io.TextIOWrapper(z2.open(n2), encoding="utf-8-sig")):
    if r["REF_DATE"] == "2025" and r["DGUID"][4:9] == "S0503" and r["Gender"] == "Total - gender" \
            and r["Age group"] == "All ages" and r["VALUE"]:
        p25[r["DGUID"][-3:]] = float(r["VALUE"])

reg = json.load(open(os.path.join(ROOT, "web", "public", "data", "regions.json"), encoding="utf-8"))
sc = json.load(open(os.path.join(ROOT, "web", "public", "data", "scores.json"), encoding="utf-8"))
old = json.load(open(OLD, encoding="utf-8"))
mx, n = 0.0, 0
for x in reg["cma"]:
    m = x["metrics"].get("large_employer_locations_per_10k", {})
    if m.get("status") == "ok" and x["id"] in tot and x["id"] in p25:
        mine = 1e4 * (tot[x["id"]] - pub[x["id"]]) / p25[x["id"]]
        mx = max(mx, abs(mine - m["value"]))
        n += 1
say(f"large_employer_locations_per_10k (excl. 61/62/91): {n} CMAs checked, max |mine - bundle| {mx:.3f}")
say("sample:", [(x["name"][:14], round(1e4 * (tot[x["id"]] - pub[x["id"]]) / p25[x["id"]], 2),
                 x["metrics"]["large_employer_locations_per_10k"]["value"]) for x in reg["cma"] if x["id"] in ("320", "935", "705", "595", "602", "505")])

STAGES = {"science": ["science_works_per_100k", "science_top10_share_pct", "tricouncil_grants_per_capita",
                      "research_chairs_per_100k"],
          "patents": ["patents_per_100k"],
          "startups": ["ki_business_locations_per_1k", "business_opening_rate"],
          "scaleup": ["vc_per_capita", "large_employer_locations_per_10k"]}
ORDER = list(STAGES)


def pct(vals):
    xs = list(vals.values())
    return {k: 100 * (sum(x < v for x in xs) + 0.5 * sum(x == v for x in xs)) / len(xs) for k, v in vals.items()}


def label(s):
    br = [(a, b) for a, b in zip(ORDER, ORDER[1:]) if s[a] is not None and s[b] is not None and s[a] > 50 and s[a] - s[b] >= 20]
    if any(s[k] is None for k in ORDER):
        return "not computable"
    # Patents leaking abroad: not assessable with CIPO data (M3), never raised.
    if any(a in ("science", "patents") for a, _ in br):
        return "Science ahead of startups"
    if any(a == "startups" for a, _ in br):
        return "Startups ahead of scaleups"
    if s["scaleup"] >= s["science"] + 20 and s["science"] <= 50:
        return "Growth ahead of research"
    if all(s[k] > 60 for k in ORDER):
        return "Chain works"
    return "Low across stages / No clear break"


for lvl in ("cma", "er"):
    peers = [r for r in reg[lvl] if r.get("peer_set")]
    P = {}
    for ind in {i for v in STAGES.values() for i in v}:
        vals = {r["id"]: r["metrics"][ind]["value"] for r in peers
                if r["metrics"].get(ind, {}).get("status") == "ok" and isinstance(r["metrics"][ind]["value"], (int, float))}
        P[ind] = pct(vals) if len(vals) >= 3 else {}
    stored = {r["id"]: r for r in sc[lvl]["regions"]}
    mism, labels = 0, Counter()
    for r in peers:
        s = {}
        for st, inds in STAGES.items():
            used = [P[i][r["id"]] for i in inds if r["id"] in P[i]]
            s[st] = sum(used) / len(used) if used else None
        lab = label(s)
        labels[lab] += 1
        t = stored[r["id"]]
        for st in ORDER:
            a, b = s[st], t["stages"][st]["score"]
            if (a is None) != (b is None) or (a is not None and abs(a - b) > 0.011):
                mism += 1
        if lab != t["track1"]["outcome"]["label"]:
            mism += 1
            say(f"   LABEL MISMATCH {r['name']}: mine {lab} stored {t['track1']['outcome']['label']}")
        if t["track1"].get("ip_leakage_warning"):
            say(f"   leakage warning raised for {r['name']}")
    say(f"{lvl}: peers {len(peers)}; mismatches vs scores.json {mism}; labels {dict(labels)}")
say("scores.json rules:", sc["cma"].get("rules"))

say("\n## Track 1 labels changed vs origin/main scores.json")
oldl = {r["id"]: r["track1"]["outcome"]["label"] for r in old["cma"]["regions"]}
newl = {r["id"]: (r["name"], r["track1"]["outcome"]["label"]) for r in sc["cma"]["regions"]}
ch = [(nm, oldl.get(u), lab) for u, (nm, lab) in newl.items() if oldl.get(u) != lab]
for c in sorted(ch):
    say("  ", c)
say(f"  {len(ch)} changed")
say("\n## The 7 diagnoses audit M7 named (Regina, Thunder Bay, Winnipeg, Victoria, Ottawa-Gatineau, Trois-Rivieres, Windsor)")
for u in ("705", "595", "602", "935", "505", "442", "559"):
    nm, lab = newl[u]
    st = next(r for r in sc["cma"]["regions"] if r["id"] == u)["stages"]
    say(f"  {nm}: {oldl[u]} -> {lab}; stages { {k: st[k]['score'] for k in ORDER} }")
er = Counter(r["track1"]["outcome"]["label"] for r in sc["er"]["regions"])
say("ER labels:", dict(er))

with open(os.path.join(ROOT, "qa", "audit", "f05_chain.out.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(out_lines) + "\n")

say("\n## Spot check: patents stage and its input, 6 CMAs and 3 ERs (now / origin/main)")
oldr = {lvl: {r["id"]: r for r in old[lvl]["regions"]} for lvl in ("cma", "er")}
for lvl, ids in (("cma", ("535", "462", "559", "835", "505", "541", "933")), ("er", ("3530", "2440", "3570"))):
    for u in ids:
        n_ = next(r for r in sc[lvl]["regions"] if r["id"] == u)
        o_ = oldr[lvl].get(u)
        x = next(r for r in reg[lvl] if r["id"] == u)["metrics"]["patents_per_100k"]
        say(f"  {lvl} {u} {n_['name'][:22]}: per100k {x.get('value')}; stages now "
            f"{ {k: n_['stages'][k]['score'] for k in ORDER} } / main { {k: o_['stages'][k]['score'] for k in ORDER} if o_ else None}; "
            f"label {n_['track1']['outcome']['label']} / {o_['track1']['outcome']['label'] if o_ else None}")
with open(os.path.join(ROOT, "qa", "audit", "f05_chain.out.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(out_lines) + "\n")