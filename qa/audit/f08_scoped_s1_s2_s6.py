"""f08 - Scoped check of the S1, S2 and S6 fixes (§20). No builder import.

(a) layers.json caveats of federal_reach / tech_funding vs the placement actually used (agreement_sites.json read as
    data; every entry re-verified: quote in the agreement's own text, value >= $50M, place resolved by MY OWN GAF
    lookup, and whether that place differs from the recipient's postal placement).
(b)(c) Full recompute of both lenses (grants.csv read directly; own patterns as e04/f03; F10 + fallback weights read as
    data; own GAF placement of the named sites) vs the rebuilt federal_funding.json and regions.json; and the rebuilt
    federal_funding.json vs the committed one (HEAD, exported with git show, argv[2]): every unit that moved.
(d) display state and audit keys of the five layers; the shown metrics of the three newly displayed layers vs
    the HEAD bundle regions.json (argv[3]) and scores.json (argv[4]).
(e) the S6 test logic on sample report texts.
Run:  .venv\\Scripts\\python -I -X utf8 qa\\audit\\f08_scoped_s1_s2_s6.py <root> <ff_HEAD.json> <regions_HEAD.json> <scores_HEAD.json>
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

ROOT = os.path.abspath(sys.argv[1])
FF_OLD, REG_OLD, SC_OLD = sys.argv[2:5]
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
OUTC = {"", "000", "996", "997", "998", "999"}

csv.field_size_limit(10 ** 8)
latest = {}
with open(os.path.join(ROOT, "data", "raw", "open_canada", "432527ab-7aac-45b5-81d6-7597107a7013", "grants.csv"),
          encoding="utf-8-sig", newline="") as f:
    for r in csv.DictReader(f):
        k = (r["owner_org"], r["ref_number"])
        a = int(r["amendment_number"] or 0)
        if k not in latest or a >= latest[k][0]:
            latest[k] = (a, r)

sites = json.load(open(os.path.join(ROOT, "pipeline", "builders", "agreement_sites.json"), encoding="utf-8"))["agreements"]
want = {(s["province"], fold(s["place"])) for s in sites}
csd, pc = defaultdict(set), defaultdict(set)
with zipfile.ZipFile(os.path.join(ROOT, "data", "raw", "population", "2021_92-151_X.zip")) as z:
    for r in csv.DictReader(io.TextIOWrapper(z.open("2021_92-151_X.csv"), encoding="latin-1")):
        c = r["CMAUID_RMRIDU"].strip()
        p = (None if c in OUTC else c, r["ERUID_REIDU"].strip())
        for d_, k in ((csd, (r["PRUID_PRIDU"], fold(r["CSDNAME_SDRNOM"]))), (pc, (r["PRUID_PRIDU"], fold(r["POPCTRRANAME_CTRPOPRRNOM"])))):
            if k in want:
                d_[k].add(p)
fw = json.load(open(os.path.join(ROOT, "data", "processed", "fsa", "fsa_weights.json"), encoding="utf-8"))
fb = json.load(open(os.path.join(ROOT, "data", "processed", "fsa", "fsa_fallback.json"), encoding="utf-8"))
W = {**fb, **fw}

say("## (a) agreement_sites.json entries, re-verified")
OVR = {}
for s in sites:
    key = (s["owner_org"], s["ref_number"])
    r = latest[key][1]
    text = " ".join(" ".join((r["prog_name_en"], r["prog_name_fr"], r["agreement_title_en"], r["agreement_title_fr"],
                              r["description_en"], r["description_fr"])).split())
    k = (s["province"], fold(s["place"]))
    m = csd.get(k) or pc.get(k) or set()
    assert len(m) == 1, s
    cma, er = next(iter(m))
    OVR[key] = {"cma": {cma: 1.0} if cma else {}, "er": {er: 1.0}}
    pm = POSTAL.match(r["recipient_postal_code"].strip().upper())
    w = W.get(pm.group(1)) if pm else None
    differs = w is None or w["cma"] != OVR[key]["cma"] or w["er"] != OVR[key]["er"]
    say(f"  {r['recipient_legal_name'][:28]}: ${float(r['agreement_value']) / 1e6:,.1f}M; quote in own text "
        f"{' '.join(s['quote'].split()) in text}; place {s['place']} -> ({cma}, {er}); postal {pm.group(1)} -> "
        f"cma {w and w['cma']} er {w and w['er']}; named site differs from postal placement: {differs}")
layers = json.load(open(os.path.join(ROOT, "web", "public", "data", "layers.json"), encoding="utf-8"))
for l in ("federal_reach", "tech_funding"):
    cav = [c for c in layers[l]["caveats"] if "postal code" in c]
    say(f"  {l} caveat: {cav}")
    c = cav[0]
    n = re.search(r"except (\d+) reviewed agreements of \$50M or more", c)
    named = re.search(r"names their site \(([^)]*)\)", c)
    say(f"    count in caveat {n and n.group(1)} vs entries {len(sites)}; places {named and named.group(1)!r}; "
        f"all >= $50M: {all(float(latest[(s['owner_org'], s['ref_number'])][1]['agreement_value']) >= 50e6 for s in sites)}; "
        f"'re-audit pending' still present: {any('re-audit pending' in x for x in layers[l]['caveats'])}")


def run(overrides):
    acc = {lvl: defaultdict(lambda: defaultdict(float)) for lvl in ("cma", "er")}
    top = {lvl: defaultdict(lambda: defaultdict(float)) for lvl in ("cma", "er")}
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
        w = overrides.get(key, w)
        if w is None:
            continue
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
    return acc, top


acc, top = run(OVR)
new = json.load(open(os.path.join(ROOT, "data", "processed", "inputs", "federal_funding.json"), encoding="utf-8"))
old = json.load(open(FF_OLD, encoding="utf-8-sig"))
mx = 0.0
for lvl in ("cma", "er"):
    for u in set(acc[lvl]) | set(new[lvl]):
        a, s = acc[lvl].get(u, {}), new[lvl].get(u, {})
        for k, sk in (("reach", "reach_total"), ("tech", "tech_total"), ("sif", "sif"), ("irap", "irap"), ("gic", "gic"),
                      ("ai", "ai"), ("quantum", "quantum"), ("semiconductors", "semiconductors")):
            mx = max(mx, abs(a.get(k, 0) / 4 - s.get(sk, 0)))
say(f"\n## (b)(c) my recompute (7 named sites) vs rebuilt federal_funding.json: max |diff| ${mx:.2f}/yr over all units and keys")
say("rebuilt vs committed (HEAD) federal_funding.json: units whose values moved")
for lvl in ("cma", "er"):
    for u in sorted(set(new[lvl]) | set(old[lvl])):
        a, b = new[lvl].get(u, {}), old[lvl].get(u, {})
        ch = {k: (b.get(k), a.get(k)) for k in set(a) | set(b) if a.get(k) != b.get(k)}
        if ch:
            say(f"  {lvl} {u}: {ch}")
fa = json.load(open(os.path.join(ROOT, "data", "processed", "inputs", "federal_funding_audit.json"), encoding="utf-8"))
say("  audit:", {k: v for k, v in fa.items() if "placed" in k})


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
rold = json.load(open(REG_OLD, encoding="utf-8-sig"))
R = {lvl: {x["id"]: x for x in reg[lvl]} for lvl in ("cma", "er")}
RO = {lvl: {x["id"]: x for x in rold[lvl]} for lvl in ("cma", "er")}
cmas = [u for u, x in R["cma"].items() if x.get("cmatype") == "B"]
say("\nper capita, mine / bundle now / bundle HEAD; rank (mine) among 41 CMAs or 76 ERs; top-agreement % mine / bundle; note")
for lvl, ids in (("cma", ("521",)), ("er", ("3515", "3510"))):
    pool = cmas if lvl == "cma" else list(R["er"])
    for key, val, lab in (("reach", "federal_reach", "federal_reach"), ("tech", "tech_funding_per_capita", "tech_funding")):
        vals = {u: acc[lvl].get(u, {}).get(key, 0) / 4 / P[lvl][u] for u in pool}
        rk = {u: i + 1 for i, u in enumerate(sorted(pool, key=lambda u: -vals[u]))}
        for u in ids:
            x, xo = R[lvl][u]["metrics"], RO[lvl][u]["metrics"]
            tot = acc[lvl][u].get(key, 0)
            tp = 100 * top[lvl][u].get(key, 0) / tot if tot else None
            say(f"  {lvl} {u} {R[lvl][u]['name'][:20]} {lab}: {vals[u]:.2f} / {x[val]['value']} / {xo[val]['value']}; "
                f"rank {rk[u]}; top {tp and round(tp, 1)} / {x.get(lab + '_top_agreement_pct', {}).get('value')}; "
                f"note starts {(x[val].get('note') or '')[:40]!r}")
diffs = []
for lvl in ("cma", "er"):
    for u, x in R[lvl].items():
        for k, m in x["metrics"].items():
            mo = RO[lvl].get(u, {}).get("metrics", {}).get(k)
            if mo != m:
                diffs.append((lvl, u, k))
say(f"\nregions.json metrics that changed vs HEAD (any key): {len(diffs)}: {diffs}")

say("\n## (d) display state")
sc = json.load(open(os.path.join(ROOT, "web", "public", "data", "scores.json"), encoding="utf-8"))
sco = json.load(open(SC_OLD, encoding="utf-8-sig"))
for l in ("patents_ip", "federal_reach", "tech_funding", "innovation_chain", "intl_patents"):
    L = layers[l]
    say(f"  {l}: display {L['display']}; audit {L.get('audit')!r}; reason {L.get('reason')!r}; "
        f"'re-audit pending' caveat: {any('re-audit pending' in c for c in L.get('caveats', []))}")
say("  scores.json identical to HEAD:", sc == sco)
say("  patents / intl / chain-input metrics changed vs HEAD:",
    [d for d in diffs if d[2] in ("patents_per_100k", "ip_retention_pct", "ip_transferred_abroad_pct",
                                  "pct_patents_per_100k", "epo_patents_per_100k", "large_employer_locations_per_10k")])
for u in ("535", "462", "825"):
    x = R["cma"][u]["metrics"]
    say(f"  {R['cma'][u]['name'][:12]}: patents {x['patents_per_100k']['value']} owned {x['ip_retention_pct']['value']} "
        f"PCT {x['pct_patents_per_100k']['value']} EPO {x['epo_patents_per_100k']['value']}; label "
        f"{next(r for r in sc['cma']['regions'] if r['id'] == u)['track1']['outcome']['label']}")

say("\n## (e) S6 test logic on sample texts")
for body in ("VERDICT: patents_ip may display", "`VERDICT: patents_ip may display`",
             "VERDICT: patents_ip may display only after X", "VERDICT: patents_ip_x may display",
             "VERDICT: patents_ip must not display until S2"):
    lines = {ln.strip().strip("`") for ln in body.splitlines()}
    say(f"  {body!r}: accepted {'VERDICT: patents_ip may display' in lines}")
report = open(os.path.join(ROOT, "qa", "VERIFICATION_REPORT.md"), encoding="utf-8").read()
s19 = next(s for s in re.split(r"\n(?=## )", report) if s.startswith("## 19"))
for l in ("patents_ip", "federal_reach", "tech_funding", "innovation_chain", "intl_patents"):
    say(f"  §19 clears {l}: {f'VERDICT: {l} may display' in {ln.strip().strip('`') for ln in s19.splitlines()}}")
with open(os.path.join(ROOT, "qa", "audit", "f08_scoped_s1_s2_s6.out.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(out_lines) + "\n")
