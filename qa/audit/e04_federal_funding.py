"""e04 - federal_reach and tech_funding after the C1, M5, M6 fixes. No builder import.

Reads Proactive Disclosure grants.csv directly; latest amendment per (owner_org, ref_number) (ties: last row, as
reproduced in d05). Own SIF pattern written from the programme names in the file. Placement via fsa_weights.json plus
fsa_fallback.json (e02). Populations 2025 from 17-10-0148-01 / 17-10-0150-01 read directly. Recipient names printed
for organisations only (never recipient_type 'P').
Run:  .venv\\Scripts\\python -I qa\\audit\\e04_federal_funding.py <repo root>
"""
import csv
import io
import json
import os
import re
import sys
import zipfile
from collections import Counter, defaultdict

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
out_lines = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    out_lines.append(s)


AI = re.compile(r"artificial intelligence|intelligence artificielle|machine learning|apprentissage automatique|"
                r"deep learning|apprentissage profond", re.I)
QU = re.compile(r"\bquantum\b|\bquantique", re.I)
SC = re.compile(r"semiconductor|semi-conducteur|semiconducteur|microelectronic|microélectronique", re.I)
AIC = re.compile(r"\bAI\b|\bIA\b")
IRAP = re.compile(r"Industrial Research Assistance Program", re.I)
GIC = re.compile(r"Global Innovation Cluster|Innovation Superclusters? Initiative", re.I)
# Own SIF test: programme name starts with the stream acronym, or spells the fund out (EN/FR).
SIF_MINE = re.compile(r"^\s*(SIF|FIS|FSI)\b|Strategic Innovation Fund|Fonds strat[ée]gique pour l.innovation", re.I)
SIF_BUILDER = re.compile(r"\bSIF\b|\bFIS\b|\bFSI\b|Strategic Innovation Fund|Fonds strat\S*gique pour l.innovation", re.I)
SIF_LOOSE = re.compile(r"SIF|FIS\b|FSI\b|strategic innovation|strat\S*gique pour l", re.I)
INTER = re.compile(r"Canadian Institute for Advanced Research|\bCIFAR\b|\bMitacs\b|Digital Research Alliance|"
                   r"Alliance de recherche num|Canadian Microelectronics Corporation|CMC Microsystems|Supercluster|"
                   r"Supergrappe", re.I)

csv.field_size_limit(10 ** 8)
latest = {}
with open(os.path.join(ROOT, "data", "raw", "open_canada", "432527ab-7aac-45b5-81d6-7597107a7013", "grants.csv"),
          encoding="utf-8-sig", newline="") as f:
    for r in csv.DictReader(f):
        k = (r["owner_org"], r["ref_number"])
        a = int(r["amendment_number"])
        if k not in latest or a >= latest[k][0]:
            latest[k] = (a, r)

POSTAL = re.compile(r"^([A-Z]\d[A-Z])\s?\d[A-Z]\d$")
fw = json.load(open(os.path.join(ROOT, "data", "processed", "fsa", "fsa_weights.json"), encoding="utf-8"))
fb = json.load(open(os.path.join(ROOT, "data", "processed", "fsa", "fsa_fallback.json"), encoding="utf-8"))
W = {**fb, **fw}

progs_mine, progs_builder, progs_loose = Counter(), Counter(), Counter()
sif_out_of_window = Counter()
acc = {lvl: defaultdict(lambda: defaultdict(float)) for lvl in ("cma", "er")}
contrib = {lvl: defaultdict(list) for lvl in ("cma", "er")}  # (dollars at unit, kind, recipient, inter)
aud = defaultdict(float)
recips = defaultdict(float)
for _a, r in latest.values():
    start = r["agreement_start_date"][:10]
    prog = r["prog_name_en"] + " " + r["prog_name_fr"]
    try:
        d = float(r["agreement_value"])
    except ValueError:
        continue
    if SIF_LOOSE.search(prog) and not ("2021-04-01" <= start <= "2025-03-31"):
        sif_out_of_window[r["prog_name_en"][:40]] += 1
    if not ("2021-04-01" <= start <= "2025-03-31"):
        continue
    if SIF_MINE.search(prog):
        progs_mine[r["prog_name_en"][:60]] += d
    if SIF_BUILDER.search(prog):
        progs_builder[r["prog_name_en"][:60]] += d
    if SIF_LOOSE.search(prog):
        progs_loose[r["prog_name_en"][:60]] += d
    text = " ".join((r["prog_name_en"], r["prog_name_fr"], r["agreement_title_en"], r["agreement_title_fr"],
                     r["description_en"], r["description_fr"]))
    areas = [a for a, rx in (("ai", AI), ("quantum", QU), ("semiconductors", SC)) if rx.search(text)]
    if "ai" not in areas and AIC.search(text):
        areas.append("ai")
    reach = [k for k, rx in (("irap", IRAP), ("sif", SIF_MINE), ("gic", GIC)) if rx.search(prog)]
    if not areas and not reach:
        continue
    for k in reach:
        aud["dollars_" + k] += d
    aud["tagged"] += d
    m = POSTAL.match((r["recipient_postal_code"] or "").strip().upper())
    w = W.get(m.group(1)) if m and (r["recipient_country"] or "CA") == "CA" else None
    if w is None:
        aud["not_placed"] += d
        continue
    aud["placed"] += d
    if m.group(1) in fb:
        aud["by_fallback"] += d
    name = r["recipient_legal_name"] + " " + r["recipient_operating_name"]
    inter = "gic" in reach or bool(INTER.search(name))
    shown = "(individual)" if r["recipient_type"] == "P" else r["recipient_legal_name"][:45]
    recips[(shown, inter, m.group(1))] += d
    for lvl in ("cma", "er"):
        for u, s in w[lvl].items():
            if reach:
                acc[lvl][u]["reach"] += d * s
                contrib[lvl][u].append((d * s, "reach", shown, inter))
                for k in reach:
                    acc[lvl][u][k] += d * s
            if areas:
                acc[lvl][u]["tech"] += d * s
                contrib[lvl][u].append((d * s, "tech", shown, inter))
                for a in areas:
                    acc[lvl][u][a] += d * s

say("## SIF programme names in the window (own pattern) and $M")
for p, v in progs_mine.most_common():
    say(f"  {p}: {v / 1e6:,.1f}")
say(f"  total own pattern {sum(progs_mine.values()) / 1e6:,.1f}; builder pattern {sum(progs_builder.values()) / 1e6:,.1f}")
say("  names the builder pattern matches but mine does not:", sorted(set(progs_builder) - set(progs_mine)))
say("  names a loose pattern (SIF|FIS|FSI|strategic innovation) matches but neither does:",
    sorted(set(progs_loose) - set(progs_builder) - set(progs_mine)))
say("  SIF-like programmes starting outside the window (agreements):", dict(sif_out_of_window.most_common(8)))
say("totals $M:", {k: round(v / 1e6, 1) for k, v in aud.items()})
fa = json.load(open(os.path.join(ROOT, "data", "processed", "inputs", "federal_funding_audit.json"), encoding="utf-8"))
say("federal_funding_audit.json $M:", {k: round(v / 1e6, 1) for k, v in fa.items() if k.startswith("dollars")})

stored = json.load(open(os.path.join(ROOT, "data", "processed", "inputs", "federal_funding.json"), encoding="utf-8"))
mx = 0.0
for lvl in ("cma", "er"):
    for u, a in acc[lvl].items():
        s = stored[lvl].get(u, {})
        for k, sk in (("reach", "reach_total"), ("tech", "tech_total"), ("sif", "sif")):
            mx = max(mx, abs(a[k] / 4 - s.get(sk, 0)))
say(f"every unit vs federal_funding.json (annual mean $): max |diff| {mx:.2f}")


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
say("\n## Per capita per year, mine / bundle (reach, tech, SIF share of reach)")
for lvl, ids in (("cma", ("535", "462", "505", "933", "705", "205", "105", "521", "555", "550", "001", "559")),
                 ("er", ("3530", "2440", "1210", "5920", "3510"))):
    for u in ids:
        a = acc[lvl].get(u, {})
        x = R[lvl][u]["metrics"]
        say(f"  {lvl} {u} {R[lvl][u]['name'][:24]}: reach {a.get('reach', 0) / 4 / P[lvl][u]:.2f} / "
            f"{x['federal_reach']['value']}; tech {a.get('tech', 0) / 4 / P[lvl][u]:.2f} / "
            f"{x['tech_funding_per_capita']['value']}; SIF {100 * a.get('sif', 0) / max(a.get('reach', 0), 1):.0f}% of reach")

say("\n## Concentration (M5): largest agreement and pass-through shares, mine / bundle")
for lvl, ids in (("cma", ("105", "705", "535", "462", "505", "521", "555", "559")), ("er", ("3530", "2440"))):
    for u in ids:
        x = R[lvl][u]["metrics"]
        for kind, lab in (("reach", "federal_reach"), ("tech", "tech_funding")):
            cs = [c for c in contrib[lvl][u] if c[1] == kind]
            tot = sum(c[0] for c in cs)
            if not tot:
                say(f"  {lvl} {u} {kind}: no agreements; bundle {x.get(lab + '_top_agreement_pct')}")
                continue
            top = max(cs)
            inter = sum(c[0] for c in cs if c[3])
            v = x.get(f"{lab}_top_agreement_pct", {}).get("value")
            vi = x.get(f"{lab}_intermediary_pct", {}).get("value")
            note = x[lab if kind == "reach" else "tech_funding_per_capita"]["note"] or ""
            say(f"  {lvl} {u} {R[lvl][u]['name'][:20]} {kind}: top {100 * top[0] / tot:.1f} / {v} ({top[2]}); "
                f"pass-through {100 * inter / tot:.1f} / {vi}; >50% note shown: {'one agreement is' in note}")

say("\n## >50% note: every unit")
bad = []
for lvl in ("cma", "er"):
    for u, x in R[lvl].items():
        for lab, val in (("federal_reach", "federal_reach"), ("tech_funding", "tech_funding_per_capita")):
            t = x["metrics"].get(f"{lab}_top_agreement_pct", {}).get("value")
            n = (x["metrics"].get(val, {}).get("note") or "")
            if t is not None and (t > 50) != ("one agreement is" in n):
                bad.append((lvl, u, lab, t))
say(f"  units where the note and the >50% rule disagree: {len(bad)} {bad[:10]}")
cnt = Counter()
for lvl in ("cma", "er"):
    for u, x in R[lvl].items():
        for lab in ("federal_reach", "tech_funding"):
            t = x["metrics"].get(f"{lab}_top_agreement_pct", {}).get("value")
            if t is not None:
                cnt[(lvl, lab, t > 50)] += 1
say("  units by (level, lens, one agreement > 50%):", dict(cnt))

say("\n## 0 vs N/A (M6)")
for lvl in ("cma", "er"):
    for val in ("federal_reach", "tech_funding_per_capita", "tech_funding_ai_per_capita"):
        st = Counter((x["metrics"].get(val, {}).get("status"), x["metrics"].get(val, {}).get("value") == 0) for x in R[lvl].values())
        say(f"  {lvl} {val}: (status, is zero) {dict(st)}")
    na = [(u, x["metrics"]["federal_reach"].get("note")) for u, x in R[lvl].items() if x["metrics"].get("federal_reach", {}).get("status") != "ok"]
    say(f"  {lvl} federal_reach not ok: {na[:5]}")
sc = json.load(open(os.path.join(ROOT, "web", "public", "data", "scores.json"), encoding="utf-8"))
z = [r for r in sc["cma"]["regions"] if (r.get("track2") or {}).get("reach") is not None]
say(f"  scores.json CMAs with a Track 2 reach score: {len(z)}")

say("\n## 25 largest placed recipients (reach or tech), $M over 4 years, pass-through flag, FSA")
for (nm, inter, fsa), v in sorted(recips.items(), key=lambda kv: -kv[1])[:25]:
    say(f"  {v / 1e6:8.1f}  {'PASS' if inter else '    '}  {fsa}  {nm}")

with open(os.path.join(ROOT, "qa", "audit", "e04_federal_funding.out.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(out_lines) + "\n")


# ---------------------------------------------------------------- head-office placement of the largest agreements
say("\n## 15 largest placed reach/tech agreements: recipient city vs places named in title/description")
big = []
for _a, r in latest.values():
    if not ("2021-04-01" <= r["agreement_start_date"][:10] <= "2025-03-31") or r["recipient_type"] == "P":
        continue
    prog = r["prog_name_en"] + " " + r["prog_name_fr"]
    if not (IRAP.search(prog) or SIF_MINE.search(prog) or GIC.search(prog)):
        continue
    try:
        d = float(r["agreement_value"])
    except ValueError:
        continue
    big.append((d, r))
for d, r in sorted(big, key=lambda x: -x[0])[:15]:
    txt = " ".join((r["agreement_title_en"], r["description_en"]))[:230].replace("\n", " ")
    m = POSTAL.match((r["recipient_postal_code"] or "").strip().upper())
    w = W.get(m.group(1)) if m else None
    placed = {R["cma"][k]["name"][:18]: round(v, 2) for k, v in (w or {}).get("cma", {}).items() if k in R["cma"]}
    say(f"  {d / 1e6:7.1f}  {r['recipient_legal_name'][:34]} | city {r['recipient_city'][:20]} -> {placed} | {txt}")
with open(os.path.join(ROOT, "qa", "audit", "e04_federal_funding.out.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(out_lines) + "\n")
