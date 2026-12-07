"""d09 - Follow-up on d05: (a) is the Strategic Innovation Fund matched at all? what would SIF add?
(b) what drives the top federal_reach CMAs (Charlottetown)? (c) context of acronym-only 'AI'/'IA' matches,
to judge false positives; (d) national intermediaries placed at their head office.
Latest amendment per (owner_org, ref_number); window agreement_start_date 2021-04-01..2025-03-31."""
import csv
import json
import os
import random
import re
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PD = os.path.join(ROOT, "data", "raw", "open_canada", "432527ab-7aac-45b5-81d6-7597107a7013", "grants.csv")
AI = re.compile(r"artificial intelligence|intelligence artificielle|machine learning|apprentissage automatique|"
                r"deep learning|apprentissage profond", re.I)
QU = re.compile(r"\bquantum\b|\bquantique", re.I)
SC = re.compile(r"semiconductor|semi-conducteur|semiconducteur|microelectronic|microélectronique", re.I)
AIC = re.compile(r"\bAI\b|\bIA\b")
REACH_B = re.compile(r"Industrial Research Assistance Program|Strategic Innovation Fund|Global Innovation Cluster|"
                     r"Innovation Superclusters? Initiative", re.I)
SIF_ANY = re.compile(r"^\s*SIF\b|Strategic Innovation Fund|Fonds stratégique pour l.innovation|\bFIS Volet", re.I)
POSTAL = re.compile(r"^([A-Z]\d[A-Z])\s?\d[A-Z]\d$")
out = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    out.append(s)


csv.field_size_limit(10 ** 8)
latest = {}
with open(PD, encoding="utf-8-sig", newline="") as f:
    for r in csv.DictReader(f):
        k = (r["owner_org"], r["ref_number"])
        a = int(r["amendment_number"])
        if k in latest and a < latest[k][0]:
            continue
        text = " ".join((r["prog_name_en"], r["prog_name_fr"], r["agreement_title_en"], r["agreement_title_fr"],
                         r["description_en"], r["description_fr"]))
        latest[k] = (a, r["agreement_start_date"][:10], r["recipient_country"], r["recipient_postal_code"],
                     r["agreement_value"], r["prog_name_en"], r["prog_name_fr"], text, r["owner_org"],
                     r["recipient_legal_name"] if r["recipient_type"] != "P" else "(individual)",
                     r["agreement_title_en"][:80])
fw = json.load(open(os.path.join(ROOT, "data", "processed", "fsa", "fsa_weights.json"), encoding="utf-8"))
reg = json.load(open(os.path.join(ROOT, "web", "public", "data", "regions.json"), encoding="utf-8"))
pop = {r["id"]: r["metrics"]["population"]["value"] for r in reg["cma"]}
names = {r["id"]: r["name"] for r in reg["cma"]}

sif = defaultdict(float); sif_n = 0; sif_total = 0.0; sif_progs = defaultdict(float)
reach_cma = defaultdict(list)
acr = []
for (org, ref), (a, start, ctry, postal, val, pen, pfr, text, owner, name, title) in latest.items():
    if not ("2021-04-01" <= start <= "2025-03-31"):
        continue
    try:
        d = float(val)
    except ValueError:
        continue
    prog = pen + " " + pfr
    m = POSTAL.match((postal or "").strip().upper())
    w = fw.get(m.group(1)) if m and (ctry or "CA") == "CA" else None
    if SIF_ANY.search(prog):
        sif_n += 1; sif_total += d; sif_progs[pen[:40]] += d
        if REACH_B.search(prog):
            say("  (SIF agreement matched by the builder regex:", pen, ")")
        if w:
            for u, s in w["cma"].items():
                sif[u] += d * s
    if REACH_B.search(prog) and w:
        for u, s in w["cma"].items():
            reach_cma[u].append((d * s, pen[:50], name[:50], title))
    if AIC.search(text) and not AI.search(text) and (REACH_B.search(prog) or True):
        mm = AIC.search(text)
        acr.append((pen[:45], title[:60], text[max(0, mm.start() - 50): mm.end() + 50].replace("\n", " ")))

say("## (a) Strategic Innovation Fund")
say(f"SIF agreements in window (prog name 'SIF ...' / 'Strategic Innovation Fund' / 'FIS Volet'): {sif_n}, "
    f"${sif_total / 1e6:,.1f}M; programme names: { {k: round(v / 1e6, 1) for k, v in sorted(sif_progs.items(), key=lambda kv: -kv[1])[:8]} }")
cur = {r["id"]: r["metrics"]["federal_reach"].get("value") for r in reg["cma"] if r["metrics"].get("federal_reach", {}).get("status") == "ok"}
cmas = [r["id"] for r in reg["cma"] if r.get("peer_set")]
with_sif = {u: (cur.get(u) or 0) + sif[u] / 4 / pop[u] for u in cmas}
rank_now = {u: i + 1 for i, u in enumerate(sorted(cmas, key=lambda u: -(cur.get(u) or 0)))}
rank_sif = {u: i + 1 for i, u in enumerate(sorted(cmas, key=lambda u: -with_sif[u]))}
say("CMA federal_reach $/person/yr as built vs with SIF added (rank of 41):")
for u in sorted(cmas, key=lambda u: rank_sif[u])[:12] + ["535", "462", "505", "933"]:
    say(f"  {names[u]}: {cur.get(u)} (#{rank_now[u]}) -> {with_sif[u]:.2f} (#{rank_sif[u]})")
moved = sum(1 for u in cmas if abs(rank_now[u] - rank_sif[u]) >= 5)
say(f"CMAs moving 5+ ranks when SIF is included: {moved} of 41")

say("\n## (b) What drives the top federal_reach CMAs")
for u in ("105", "001", "320", "705"):
    rows = sorted(reach_cma.get(u, []), reverse=True)
    tot = sum(x[0] for x in rows)
    say(f"  {names.get(u)} ({u}): {len(rows)} reach agreements, ${tot / 1e6:,.1f}M; top 3:")
    for d, pen, name, title in rows[:3]:
        say(f"     ${d / 1e6:,.1f}M ({100 * d / tot:.0f}%) {pen} | {name} | {title}")

say(f"\n## (c) acronym-only AI/IA matches: {len(acr)}; 30 random with context")
random.seed(7)
for pen, title, ctx in random.sample(acr, 30):
    say(f"  {pen} | {title} || ...{ctx}...")
with open(os.path.join(os.path.dirname(__file__), "d09_funding_followup.out.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(out) + "\n")
