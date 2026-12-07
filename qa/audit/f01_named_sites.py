"""f01 - Re-audit R1: megaprojects placed at the site their own description names. No builder import.

1. Reads pipeline/builders/agreement_sites.json (the list under test) and grants.csv directly (latest amendment per
   (owner_org, ref_number), last row wins on ties, as in d05/e04). For each entry: is the quote in the agreement's
   own title/description (whitespace collapsed)? Which CSDs / population centres in the GAF carry the named place,
   with their 2021 block population, CMA/CA and ER (own GAF read via csv)?
2. Lists EVERY tagged agreement (reach programme or AI/quantum/semiconductor text) of $50M+ starting in the window,
   with the recipient postal code's placement (fsa_weights.json + fsa_fallback.json, read as data) and the first 600
   characters of its English title + description, so a reader can judge whether a different site is named.
   Organisation names only (no recipient_type 'P' agreement is in this list; checked below).
Run:  .venv\\Scripts\\python -I qa\\audit\\f01_named_sites.py <repo root>
"""
import csv
import io
import json
import os
import re
import sys
import unicodedata
import zipfile
from collections import defaultdict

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

# ---- GAF: CSD and population-centre names -> population by (CMA, ER)
csd = defaultdict(lambda: defaultdict(int))
pc = defaultdict(lambda: defaultdict(int))
cmaname, ername = {}, {}
with zipfile.ZipFile(os.path.join(ROOT, "data", "raw", "population", "2021_92-151_X.zip")) as z:
    for r in csv.DictReader(io.TextIOWrapper(z.open("2021_92-151_X.csv"), encoding="latin-1")):
        cma = r["CMAUID_RMRIDU"].strip()
        cmaname[cma] = r["CMANAME_RMRNOM"]
        ername[r["ERUID_REIDU"]] = r["ERNAME_RENOM"]
        key = (cma, r["ERUID_REIDU"])
        p = int(r["DBPOP2021_IDPOP2021"] or 0)
        csd[(r["PRUID_PRIDU"], fold(r["CSDNAME_SDRNOM"]))][key] += p
        if r["POPCTRRANAME_CTRPOPRRNOM"].strip():
            pc[(r["PRUID_PRIDU"], fold(r["POPCTRRANAME_CTRPOPRRNOM"]))][key] += p

fw = json.load(open(os.path.join(ROOT, "data", "processed", "fsa", "fsa_weights.json"), encoding="utf-8"))
fb = json.load(open(os.path.join(ROOT, "data", "processed", "fsa", "fsa_fallback.json"), encoding="utf-8"))
W = {**fb, **fw}


def where(d):
    return {f"{c} {cmaname.get(c, '')[:22]} / {e} {ername.get(e, '')[:22]}": p for (c, e), p in d.items()}


def text_of(r):
    return " ".join((r["prog_name_en"], r["prog_name_fr"], r["agreement_title_en"], r["agreement_title_fr"],
                     r["description_en"], r["description_fr"]))


say("## 1. agreement_sites.json entries")
sites = json.load(open(os.path.join(ROOT, "pipeline", "builders", "agreement_sites.json"), encoding="utf-8"))["agreements"]
for s in sites:
    k = (s["owner_org"], s["ref_number"])
    r = latest.get(k, (None, None))[1]
    if r is None:
        say(f"  {k}: NOT IN FILE")
        continue
    qin = " ".join(s["quote"].split()) in " ".join(text_of(r).split())
    qdesc = " ".join(s["quote"].split()) in " ".join((r["description_en"] + " " + r["agreement_title_en"]).split())
    m = POSTAL.match((r["recipient_postal_code"] or "").strip().upper())
    w = W.get(m.group(1)) if m else None
    say(f"  {r['recipient_legal_name'][:30]} ${float(r['agreement_value']) / 1e6:,.1f}M start {r['agreement_start_date'][:10]} "
        f"prog '{r['prog_name_en'][:30]}' type {r['recipient_type']}")
    say(f"    quote in text: {qin}; in EN title/description: {qdesc}; postal FSA {m.group(1) if m else None} -> "
        f"cma {w and w['cma']} er {w and w['er']}")
    say(f"    named place '{s['place']}' pr {s['province']}: CSD {where(csd.get((s['province'], fold(s['place'])), {}))}; "
        f"pop centre {where(pc.get((s['province'], fold(s['place'])), {}))}")

say("\n## 2. Every tagged agreement of $50M+ starting 2021-04-01..2025-03-31 (organisation recipients)")
rows = []
for _a, r in latest.values():
    if not ("2021-04-01" <= r["agreement_start_date"][:10] <= "2025-03-31"):
        continue
    try:
        d = float(r["agreement_value"])
    except ValueError:
        continue
    if d < 50e6:
        continue
    t = text_of(r)
    prog = r["prog_name_en"] + " " + r["prog_name_fr"]
    tags = [n for n, rx in (("irap", IRAP), ("sif", SIF), ("gic", GIC)) if rx.search(prog)]
    tags += [n for n, rx in (("ai", AI), ("quantum", QU), ("semi", SC)) if rx.search(t)]
    if "ai" not in tags and AIC.search(t):
        tags.append("ai(acr)")
    if not tags:
        continue
    rows.append((d, r, tags))
say(f"  count {len(rows)}; total ${sum(x[0] for x in rows) / 1e6:,.1f}M; individuals among them: "
    f"{sum(x[1]['recipient_type'] == 'P' for x in rows)}")
listed = {(s["owner_org"], s["ref_number"]) for s in sites}
for d, r, tags in sorted(rows, key=lambda x: -x[0]):
    m = POSTAL.match((r["recipient_postal_code"] or "").strip().upper())
    w = W.get(m.group(1)) if m else None
    plc = {f"{c} {cmaname.get(c, '')[:16]}": round(v, 2) for c, v in (w or {}).get("cma", {}).items()}
    pler = list((w or {}).get("er", {}).keys())
    txt = " ".join((r["agreement_title_en"] + " | " + r["description_en"]).split())[:600]
    say(f"\n  ${d / 1e6:,.1f}M {tags} {'[IN LIST]' if (r['owner_org'], r['ref_number']) in listed else ''} "
        f"{r['owner_org']} {r['ref_number']}")
    say(f"    {r['recipient_legal_name'][:50]} | city {r['recipient_city'][:25]} {r['recipient_province']} "
        f"FSA {m.group(1) if m else None} -> {plc} ER {pler}")
    say(f"    {txt}")

with open(os.path.join(ROOT, "qa", "audit", "f01_named_sites.out.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(out_lines) + "\n")
