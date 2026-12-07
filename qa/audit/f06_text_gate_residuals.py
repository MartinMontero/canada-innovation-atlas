"""f06 - Round 3: reader-facing text, the gate, the Ask corpus, and the R6/R9/m4 residuals. No builder import.

1. R2/R3/R7/m7/m10/m11: scans web/src and layers.json as text (as e07).
2. R8: reads the new test in pipeline/verify/test_stage_inputs.py and checks, on a copy in memory, what it accepts.
3. R4: data/processed/chat/corpus.jsonl now vs HEAD~1 (passed as argv[2], exported with git show): entries by kind,
   and whether the STAGES.md sentence keeps "1.9%".
4. R6 residual: CIPO inventor fractions 2017-2021 and tagged in-window grants dollars in K2X, L3J, N8V (unplaced).
5. R9 / m4: smallest bases shown for intl (regpat.json) and CIPO (patents.json) and whether a minimum is applied.
Run:  .venv\\Scripts\\python -I qa\\audit\\f06_text_gate_residuals.py <repo root> <corpus_HEAD~1.jsonl>
"""
import csv
import io
import json
import os
import re
import sys
import zipfile
from collections import Counter, defaultdict

ROOT = os.path.abspath(sys.argv[1])
OLD_CORPUS = sys.argv[2]
out_lines = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    out_lines.append(s)


src = {}
for d, _, fs in os.walk(os.path.join(ROOT, "web", "src")):
    for f in fs:
        if f.endswith((".ts", ".tsx")) and not f.endswith(".test.ts"):
            p = os.path.join(d, f)
            src[os.path.relpath(p, ROOT)] = open(p, encoding="utf-8").read()
I18N = src[os.path.join("web", "src", "i18n.ts")]
SHELL = src[os.path.join("web", "src", "components", "Shell.tsx")]
INS = src[os.path.join("web", "src", "components", "Inspector.tsx")]
GUIDE = src[os.path.join("web", "src", "guide.ts")]
layers = json.load(open(os.path.join(ROOT, "web", "public", "data", "layers.json"), encoding="utf-8"))
FIVE = ("patents_ip", "federal_reach", "tech_funding", "innovation_chain", "intl_patents")

say("## R2 Inspector rendering of ok-value notes")
say("  ", [ln.strip() for ln in INS.splitlines() if "metric-note" in ln])
vn = re.search(r"export function valueNote[\s\S]*?\n}\n", I18N).group(0)
say("  valueNote:", " ".join(vn.split()))
reg = json.load(open(os.path.join(ROOT, "web", "public", "data", "regions.json"), encoding="utf-8"))
starts = Counter()
for lvl in ("cma", "er"):
    for x in reg[lvl]:
        for k in ("federal_reach", "tech_funding_per_capita", "tech_funding_ai_per_capita",
                  "tech_funding_quantum_per_capita", "tech_funding_semiconductors_per_capita"):
            n = (x["metrics"].get(k) or {}).get("note") or ""
            kind = ("one-agreement" if re.match(r"one agreement is \d+% of this total", n) else
                    "zero" if n.startswith("0: no disclosed agreement") else
                    "one-agreement NOT at start" if "one agreement is" in n else "other")
            starts[(k, kind)] += 1
say("  notes by kind (a kind valueNote cannot see would be 'NOT at start'):", dict(starts))
say("  map tooltip / legend mention of a dominant agreement:",
    [f for f in src if re.search(r"one agreement|une seule entente", src[f]) and "i18n" not in f])

say("\n## R3 intl labels and lens text")
say("  ", re.findall(r"(?:pct|epo)_patents_per_100k: \{[^}]*\}", I18N))
for lang in ("en", "fr"):
    m = re.search(r"intl_patents: \{ en: (\"[^\"]*\"), fr: (\"[^\"]*\")", SHELL)
    say(f"  lens {lang}:", m.group(1 if lang == "en" else 2)[:140] if m else None)
say("  caveat:", layers["intl_patents"]["caveats"][0])

say("\n## R7 REACH.status")
say("  ", " ".join(re.search(r"status: \{\s*en: \"Not shown yet[^}]*\}", GUIDE).group(0).split()))

say("\n## R1 caveat text vs named-site placement")
for l in ("federal_reach", "tech_funding"):
    say(f"  {l}:", [c for c in layers[l]["caveats"] if "postal code" in c or "named" in c])

say("\n## m7 inspector label for funding; m10 caveat lang; m11 chain CAs")
say("  ", re.findall(r"(?:federal_reach|tech_funding_per_capita): \{[^}]*\}", I18N))
say("  ", [ln.strip() for ln in SHELL.splitlines() if "caveats" in ln and "lang=" in ln])
sc = json.load(open(os.path.join(ROOT, "web", "public", "data", "scores.json"), encoding="utf-8"))
say("  CA labels in scores.json:", Counter(r["track1"]["outcome"]["label"] for r in sc["cma"]["regions"]
                                           if next(y for y in reg["cma"] if y["id"] == r["id"]).get("cmatype") == "CA"))
sp = open(os.path.join(ROOT, "pipeline", "builders", "score_pipeline.py"), encoding="utf-8").read()
say("  m9 track2 calls:", [ln.strip() for ln in sp.splitlines() if re.search(r"track2\(", ln)])
spec = open(os.path.join(ROOT, "docs", "SPEC.md"), encoding="utf-8").read()
say("  m1 SPEC F10 lines mentioning 'area-weighted':",
    [ln.strip()[:160] for ln in spec.splitlines() if "F10" in ln and "area" in ln.lower()][:4])

say("\n## R8 test")
t = open(os.path.join(ROOT, "pipeline", "verify", "test_stage_inputs.py"), encoding="utf-8").read()
body = re.search(r"def test_audit_keys_name_a_real_verdict[\s\S]*?\n\n\n", t).group(0)
say("  ", " | ".join(ln.strip() for ln in body.splitlines() if ln.strip()))
report = open(os.path.join(ROOT, "qa", "VERIFICATION_REPORT.md"), encoding="utf-8").read()
sections = re.split(r"\n(?=## )", report)
for lid, ref in (("patents_ip", "qa/VERIFICATION_REPORT.md §18"), ("federal_reach", "qa/VERIFICATION_REPORT.md §18"),
                 ("federal_reach", "qa/VERIFICATION_REPORT.md §17")):
    num = re.search(r"§(\d+)", ref).group(1)
    b = next((s for s in sections if re.match(rf"## {num}[ .]", s)), None)
    say(f"  {lid} with {ref}: test would {'PASS' if b and f'VERDICT: {lid} may display' in b else 'FAIL'}")
say("  substring weakness: 'VERDICT: patents_ip may display' would also match a line "
    "'VERDICT: patents_ip may display only after ...'? ",
    "VERDICT: patents_ip may display" in "VERDICT: patents_ip may display only after X")

say("\n## R4 Ask corpus")
new = [json.loads(l) for l in open(os.path.join(ROOT, "data", "processed", "chat", "corpus.jsonl"), encoding="utf-8") if l.strip()]
old = [json.loads(l) for l in open(OLD_CORPUS, encoding="utf-8-sig") if l.strip()]
kind = lambda e: str(e.get("id", "")).split(":")[0]
say("  entries HEAD~1 / now:", len(old), "/", len(new), "; by kind old", dict(Counter(map(kind, old))), "new", dict(Counter(map(kind, new))))
txt = "\n".join(json.dumps(e, ensure_ascii=False) for e in new)
say("  contains 'Canadian party. 9% of applications':", "Canadian party. 9% of applications" in txt,
    "; contains '1.9% of applications':", "1.9% of applications" in txt)
say("  old entries absent now, by id prefix:", dict(Counter(":".join(str(e.get("id", "")).split(":")[:2]) for e in old
                                                           if e.get("id") not in {x.get("id") for x in new}).most_common(12)))

say("\n## R6 residual: unplaced FSAs whose votes name one CMA")
POSTAL = re.compile(r"^([A-Z]\d[A-Z])\s?\d[A-Z]\d$")
FS = {"K2X", "L3J", "N8V"}


def parts(name):
    with zipfile.ZipFile(os.path.join(ROOT, "data", "raw", "cipo", name)) as z, z.open(z.infolist()[0]) as fh:
        it = io.TextIOWrapper(fh, encoding="utf-8", newline="")
        head = next(it).rstrip("\r\n").split("|")
        for ln in it:
            row = ln.rstrip("\r\n").split("|")
            if len(row) == len(head):
                yield row


filed = set()
for p in ("PT_main_1_to_2000000_2024-10-11.zip", "PT_main_2000001_to_4000000_2024-10-11.zip"):
    for r in parts(p):
        if r[1][:4].isdigit() and 2017 <= int(r[1][:4]) <= 2021:
            filed.add(r[0])
inv = defaultdict(list)
for p in ("PT_interested_party_1_to_2000000_2024-10-11.zip", "PT_interested_party_2000001_to_4000000_2024-10-11.zip"):
    for r in parts(p):
        if r[0] in filed and r[3] == "INVT":
            inv[r[0]].append((r[17], r[16]))
fr = Counter()
for pn, people in inv.items():
    for c, postal in people:
        m = POSTAL.match(postal.strip().upper())
        if c == "CA" and m and m.group(1) in FS:
            fr[m.group(1)] += 1 / len(people)
csv.field_size_limit(10 ** 8)
latest = {}
with open(os.path.join(ROOT, "data", "raw", "open_canada", "432527ab-7aac-45b5-81d6-7597107a7013", "grants.csv"),
          encoding="utf-8-sig", newline="") as f:
    for r in csv.DictReader(f):
        m = POSTAL.match((r["recipient_postal_code"] or "").strip().upper())
        if not m or m.group(1) not in FS:
            continue
        k = (r["owner_org"], r["ref_number"])
        a = int(r["amendment_number"] or 0)
        if k not in latest or a >= latest[k][0]:
            latest[k] = (a, r)
TAG = re.compile(r"Industrial Research Assistance Program|^\s*(SIF|FIS|FSI)\b|Strategic Innovation Fund|Global Innovation "
                 r"Cluster|artificial intelligence|intelligence artificielle|machine learning|\bquantum\b|semiconductor", re.I)
dol = Counter()
for _a, r in latest.values():
    if "2021-04-01" <= r["agreement_start_date"][:10] <= "2025-03-31":
        t = " ".join((r["prog_name_en"], r["agreement_title_en"], r["description_en"]))
        if TAG.search(t):
            try:
                dol[POSTAL.match(r["recipient_postal_code"].strip().upper()).group(1)] += float(r["agreement_value"])
            except ValueError:
                pass
for f_ in sorted(FS):
    say(f"  {f_}: patent fractions 2017-2021 {fr[f_]:.1f}; tagged in-window dollars (approx. tag) ${dol[f_] / 1e6:.2f}M")

say("\n## R9 / m4 smallest bases shown")
rp = json.load(open(os.path.join(ROOT, "data", "processed", "inputs", "regpat.json"), encoding="utf-8"))
pt = json.load(open(os.path.join(ROOT, "data", "processed", "inputs", "patents.json"), encoding="utf-8"))
for lvl in ("cma", "er"):
    R = {x["id"]: x for x in reg[lvl]}
    rows = sorted((v.get("pct_total", 0), u) for u, v in rp[lvl].items() if u in R)[:4]
    say(f"  intl {lvl} smallest PCT totals (5 yrs, total, shown value, status):",
        [(R[u]["name"][:16], round(t, 3), R[u]["metrics"]["pct_patents_per_100k"].get("value"),
          R[u]["metrics"]["pct_patents_per_100k"].get("status")) for t, u in rows])
    rows = sorted((v.get("patents_total", 0), u) for u, v in pt[lvl].items() if u in R)[:4]
    say(f"  CIPO {lvl} smallest totals:", [(R[u]["name"][:16], round(t, 2), R[u]["metrics"]["patents_per_100k"].get("value"),
                                           R[u]["metrics"]["patents_per_100k"].get("status")) for t, u in rows])
mt = open(os.path.join(ROOT, "pipeline", "builders", "metrics.py"), encoding="utf-8").read()
say("  minimum-base constants in metrics.py:", re.findall(r"^(MIN_\w+) = .*$", mt, re.M))
with open(os.path.join(ROOT, "qa", "audit", "f06_text_gate_residuals.out.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(out_lines) + "\n")
