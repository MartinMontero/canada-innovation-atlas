"""d07 - How much of the Scale-up stage (locations with 100+ employees per 10k) is public sector, and does it
drive the Track 1 diagnosis? Reads 33-10-1176-01 directly; re-labels with the d06 rules."""
import csv
import io
import json
import os
import zipfile
from collections import Counter, defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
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
for r in csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig")):
    if r["DGUID"][4:9] != "S0503" or r["Employment size"] not in BIG or not r["VALUE"]:
        continue
    k = r["North American Industry Classification System (NAICS)"]
    if k == "Total, all industries [1]":
        tot[r["DGUID"][-3:]] += float(r["VALUE"])
    elif k in PUB:
        pub[r["DGUID"][-3:]] += float(r["VALUE"])

reg = json.load(open(os.path.join(ROOT, "web", "public", "data", "regions.json"), encoding="utf-8"))
sc = json.load(open(os.path.join(ROOT, "web", "public", "data", "scores.json"), encoding="utf-8"))
peers = {r["id"]: r for r in reg["cma"] if r.get("peer_set")}
stored = {r["id"]: r for r in sc["cma"]["regions"]}


def pct(vals):
    xs = list(vals.values())
    return {k: 100 * (sum(x < v for x in xs) + 0.5 * sum(x == v for x in xs)) / len(xs) for k, v in vals.items()}


p25 = {u: r["metrics"]["population"]["value"] for u, r in peers.items()}
a = pct({u: 1e4 * tot[u] / p25[u] for u in peers})
b = pct({u: 1e4 * (tot[u] - pub[u]) / p25[u] for u in peers})
ORDER = ["science", "patents", "startups", "scaleup"]


def label(s):
    br = [(x, y) for x, y in zip(ORDER, ORDER[1:]) if s[x] > 50 and s[x] - s[y] >= 20]
    if any(x in ("science", "patents") for x, _ in br):
        return "Science ahead of startups"
    if any(x == "startups" for x, _ in br):
        return "Startups ahead of scaleups"
    if s["scaleup"] >= s["science"] + 20 and s["science"] <= 50:
        return "Growth ahead of research"
    if all(s[k] > 60 for k in ORDER):
        return "Chain works"
    return "Low across stages / No clear break"


changes = []
for u, r in sorted(peers.items(), key=lambda kv: -pub[kv[0]] / tot[kv[0]]):
    s = {st: stored[u]["stages"][st]["score"] for st in ORDER}
    s2 = dict(s, scaleup=b[u])
    l1, l2 = stored[u]["track1"]["outcome"]["label"], label(s2)
    if l1 != l2:
        changes.append((r["name"], l1, l2))
    say(f"{r['name'][:28]:28} public share of 100+ locations {100 * pub[u] / tot[u]:5.1f}%  scale-up pct as built "
        f"{a[u]:5.1f} (stored {s['scaleup']}) -> without 61/62/91 {b[u]:5.1f}  label {l1} -> {l2}")
say(f"\nlabels that change when education, health and public administration are left out: {len(changes)}")
for c in changes:
    say("  ", c)
say("label counts as built:", dict(Counter(stored[u]["track1"]["outcome"]["label"] for u in peers)))
with open(os.path.join(os.path.dirname(__file__), "d07_scaleup_public_sector.out.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(out_lines) + "\n")
