"""f03 - federal_reach and tech_funding after the R1 and R2 fixes. No builder import.

Same reading as e04 (grants.csv directly; latest amendment per (owner_org, ref_number); own SIF/IRAP/GIC/area
patterns; F10 + fallback weights read as data; 2025 populations from 17-10-0148/0150-01 read directly). New here:
the six agreements of agreement_sites.json are re-placed using MY OWN GAF lookup of the named place (CSD name first,
else population-centre name; every block carrying that name must lie in one CMA/CA and ER), not the builder's
named_sites(). Then: every unit vs federal_funding.json; per capita and ranks for the units the brief names, before
(postal) and after (named site); the Umicore/Loyalist residual; the >50% note on every unit, rounded as shown.
Run:  .venv\\Scripts\\python -I qa\\audit\\f03_federal_funding.py <repo root>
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


AI = re.compile(r"artificial intelligence|intelligence artificielle|machine learning|apprentissage automatique|"
                r"deep learning|apprentissage profond", re.I)
QU = re.compile(r"\bquantum\b|\bquantique", re.I)
SC = re.compile(r"semiconductor|semi-conducteur|semiconducteur|microelectronic|microélectronique", re.I)
AIC = re.compile(r"\bAI\b|\bIA\b")
IRAP = re.compile(r"Industrial Research Assistance Program", re.I)
GIC = re.compile(r"Global Innovation Cluster|Innovation Superclusters? Initiative", re.I)
SIF = re.compile(r"^\s*(SIF|FIS|FSI)\b|Strategic Innovation Fund|Fonds strat[ée]gique pour l.innovation", re.I)
INTER = re.compile(r"Canadian Institute for Advanced Research|\bCIFAR\b|\bMitacs\b|Digital Research Alliance|"
                   r"Alliance de recherche num|Canadian Microelectronics Corporation|CMC Microsystems|Supercluster|"
                   r"Supergrappe", re.I)
POSTAL = re.compile(r"^([A-Z]\d[A-Z])\s?\d[A-Z]\d$")

csv.field_size_limit(10 ** 8)
latest = {}
with open(os.path.join(ROOT, "data", "raw", "open_canada", "432527ab-7aac-45b5-81d6-7597107a7013", "grants.csv"),
          encoding="utf-8-sig", newline="") as f:
    for r in csv.DictReader(f):
        k = (r["owner_org"], r["ref_number"])
        a = int(r["amendment_number"] or 0)
        if k not in latest or a >= latest[k][0]:
            latest[k] = (a, r)

# own GAF lookup of the named places
sites = json.load(open(os.path.join(ROOT, "pipeline", "builders", "agreement_sites.json"), encoding="utf-8"))["agreements"]
want = {(s["province"], fold(s["place"])) for s in sites}
csd, pc = defaultdict(set), defaultdict(set)
OUT = {"996", "997", "998", "999", "000", ""}
with zipfile.ZipFile(os.path.join(ROOT, "data", "raw", "population", "2021_92-151_X.zip")) as z:
    for r in csv.DictReader(io.TextIOWrapper(z.open("2021_92-151_X.csv"), encoding="latin-1")):
        c = r["CMAUID_RMRIDU"].strip()
        p = (None if c in OUT else c, r["ERUID_REIDU"].strip())
        k1 = (r["PRUID_PRIDU"], fold(r["CSDNAME_SDRNOM"]))
        k2 = (r["PRUID_PRIDU"], fold(r["POPCTRRANAME_CTRPOPRRNOM"]))
        if k1 in want:
            csd[k1].add(p)
        if k2 in want:
            pc[k2].add(p)
OVR = {}
for s in sites:
    k = (s["province"], fold(s["place"]))
    m = csd.get(k) or pc.get(k) or set()
    say(f"named place {s['place']}: {sorted(m, key=str)} ({'CSD' if k in csd else 'population centre'})")
    assert len(m) == 1, s
    cma, er = next(iter(m))
    OVR[(s["owner_org"], s["ref_number"])] = {"cma": {cma: 1.0} if cma else {}, "er": {er: 1.0}}

fw = json.load(open(os.path.join(ROOT, "data", "processed", "fsa", "fsa_weights.json"), encoding="utf-8"))
fb = json.load(open(os.path.join(ROOT, "data", "processed", "fsa", "fsa_fallback.json"), encoding="utf-8"))
W = {**fb, **fw}


def run(overrides):
    acc = {lvl: defaultdict(lambda: defaultdict(float)) for lvl in ("cma", "er")}
    top = {lvl: defaultdict(lambda: defaultdict(float)) for lvl in ("cma", "er")}
    aud = defaultdict(float)
    for key, (_a, r) in latest.items():
        if not ("2021-04-01" <= r["agreement_start_date"][:10] <= "2025-03-31"):
            continue
        try:
            d = float(r["agreement_value"])
        except ValueError:
            continue
        prog = r["prog_name_en"] + " " + r["prog_name_fr"]
        text = " ".join((prog, r["agreement_title_en"], r["agreement_title_fr"], r["description_en"], r["description_fr"]))
        areas = [a for a, rx in (("ai", AI), ("quantum", QU), ("semiconductors", SC)) if rx.search(text)]
        if "ai" not in areas and AIC.search(text):
            areas.append("ai")
        reach = [k for k, rx in (("irap", IRAP), ("sif", SIF), ("gic", GIC)) if rx.search(prog)]
        if not areas and not reach:
            continue
        m = POSTAL.match((r["recipient_postal_code"] or "").strip().upper())
        w = W.get(m.group(1)) if m and (r["recipient_country"] or "CA") == "CA" else None
        if key in overrides:
            w = overrides[key]
            aud["named_site"] += d
        if w is None:
            aud["not_placed"] += d
            continue
        aud["placed"] += d
        for lvl in ("cma", "er"):
            for u, s in w[lvl].items():
                if reach:
                    acc[lvl][u]["reach"] += d * s
                    top[lvl][u]["reach"] = max(top[lvl][u]["reach"], d * s)
                    for k in reach:
                        acc[lvl][u][k] += d * s
                if areas:
                    acc[lvl][u]["tech"] += d * s
                    top[lvl][u]["tech"] = max(top[lvl][u]["tech"], d * s)
                    for a in areas:
                        acc[lvl][u][a] += d * s
    return acc, top, aud


after, top_after, aud = run(OVR)
before, _, _ = run({})
say("totals $M (after):", {k: round(v / 1e6, 1) for k, v in aud.items()})
fa = json.load(open(os.path.join(ROOT, "data", "processed", "inputs", "federal_funding_audit.json"), encoding="utf-8"))
say("federal_funding_audit.json $M:", {k: round(v / 1e6, 1) for k, v in fa.items() if k.startswith("dollars")})
stored = json.load(open(os.path.join(ROOT, "data", "processed", "inputs", "federal_funding.json"), encoding="utf-8"))
mx, n = 0.0, 0
for lvl in ("cma", "er"):
    for u in set(after[lvl]) | set(stored[lvl]):
        a, s = after[lvl].get(u, {}), stored[lvl].get(u, {})
        for k, sk in (("reach", "reach_total"), ("tech", "tech_total"), ("sif", "sif"), ("semiconductors", "semiconductors")):
            mx = max(mx, abs(a.get(k, 0) / 4 - s.get(sk, 0)))
        n += 1
say(f"every unit ({n}) vs federal_funding.json (annual mean $): max |diff| {mx:.2f}")


def pop(pid8, t, n, year):
    z = zipfile.ZipFile(os.path.join(ROOT, "data", "raw", "statcan", f"{pid8}-eng.zip"))
    name = [x for x in z.namelist() if not x.endswith("MetaData.csv")][0]
    out = {}
    for r in csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig")):
        if (r["REF_DATE"] == year and r["DGUID"][4:9] in t and r["Gender"] == "Total - gender"
                and r["Age group"] == "All ages" and r["VALUE"]):
            out[r["DGUID"][-n:]] = float(r["VALUE"])
    return out


P = {"cma": pop("17100148", ("S0503", "S0504"), 3, "2025"), "er": pop("17100150", ("S0500",), 4, "2025")}
reg = json.load(open(os.path.join(ROOT, "web", "public", "data", "regions.json"), encoding="utf-8"))
R = {lvl: {x["id"]: x for x in reg[lvl]} for lvl in ("cma", "er")}
cma_ids = [u for u, x in R["cma"].items() if x.get("cmatype") == "B"]


def rank(acc, lvl, ids, key):
    vals = {u: acc[lvl].get(u, {}).get(key, 0) / 4 / P[lvl][u] for u in ids if u in P[lvl]}
    order = sorted(vals, key=lambda u: -vals[u])
    return vals, {u: i + 1 for i, u in enumerate(order)}


say(f"\nCMAs (type B) in regions.json: {len(cma_ids)}; ERs: {len(R['er'])}")
for key, lab, val in (("reach", "federal_reach", "federal_reach"), ("tech", "tech_funding", "tech_funding_per_capita")):
    for lvl, ids, show in (("cma", cma_ids, ("559", "535", "835", "450", "462", "521")),
                           ("er", list(R["er"]), ("3570", "3530", "2435", "4740", "3540", "5960", "4860", "3515", "3510"))):
        va, ra = rank(after, lvl, ids, key)
        vb, rb = rank(before, lvl, ids, key)
        say(f"\n## {lab} {lvl}: postal-only -> named site (mine) / bundle; rank among {len(ids)}")
        for u in show:
            if u not in R[lvl]:
                continue
            m = R[lvl][u]["metrics"].get(val, {})
            vau = after[lvl].get(u, {}).get(key, 0) / 4 / P[lvl][u]
            vbu = before[lvl].get(u, {}).get(key, 0) / 4 / P[lvl][u]
            say(f"  {u} {R[lvl][u]['name'][:26]}: {vbu:.2f} (rank {rb.get(u, '-')}) -> {vau:.2f} (rank {ra.get(u, '-')}) "
                f"/ bundle {m.get('value')} [{m.get('status')}]")

# Umicore residual: K0H split vs the named Loyalist Township (Kingston CMA 521, ER 3515)
k = ("ic", "033-2023-2024-Q2-514586")
d = float(latest[k][1]["agreement_value"])
say(f"\n## Umicore (${d / 1e6:,.1f}M, 'Loyalist Township', GAF: Kingston 521 / ER 3515) under the K0H split: "
    f"Kingston CMA gets {fw['K0H']['cma'].get('521', 0) * d / 1e6:,.1f}M, outside any CMA/CA "
    f"{(1 - sum(fw['K0H']['cma'].values())) * d / 1e6:,.1f}M, ER 3510 {fw['K0H']['er'].get('3510', 0) * d / 1e6:,.1f}M")
ov2 = dict(OVR)
ov2[k] = {"cma": {"521": 1.0}, "er": {"3515": 1.0}}
alt, _, _ = run(ov2)
for lvl, ids, us in (("cma", cma_ids, ("521",)), ("er", list(R["er"]), ("3515", "3510"))):
    v0, r0 = rank(after, lvl, ids, "reach")
    v1, r1 = rank(alt, lvl, ids, "reach")
    for u in us:
        say(f"  {lvl} {u} {R[lvl][u]['name'][:22]} reach {v0[u]:.2f} (rank {r0[u]}) -> {v1[u]:.2f} (rank {r1[u]})")

say("\n## >50% note on every unit, judged on the share as shown (rounded to an integer, as metrics.py now does)")
bad, cnt, edge = [], Counter(), []
for lvl in ("cma", "er"):
    for u, x in R[lvl].items():
        for lab, val in (("federal_reach", "federal_reach"), ("tech_funding", "tech_funding_per_capita")):
            mm = x["metrics"]
            note = mm.get(val, {}).get("note") or ""
            tot = after[lvl].get(u, {}).get("reach" if lab == "federal_reach" else "tech", 0)
            tp = top_after[lvl].get(u, {}).get("reach" if lab == "federal_reach" else "tech", 0)
            if not tot:
                cnt[(lvl, lab, "no agreement", note.startswith("0: no disclosed agreement"))] += 1
                continue
            share = round(100 * tp / tot)
            has = re.search(r"one agreement is (\d+)%", note)
            cnt[(lvl, lab, share > 50)] += 1
            if (share > 50) != bool(has) or (has and int(has.group(1)) != share):
                bad.append((lvl, u, lab, share, has and has.group(0)))
            if 50 <= 100 * tp / tot <= 50.5:
                edge.append((lvl, u, lab, round(100 * tp / tot, 3), bool(has)))
say(f"  disagreements: {len(bad)} {bad[:10]}")
say(f"  units whose exact share is in [50, 50.5]: {edge}")
say(f"  counts: {dict(cnt)}")
with open(os.path.join(ROOT, "qa", "audit", "f03_federal_funding.out.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(out_lines) + "\n")
