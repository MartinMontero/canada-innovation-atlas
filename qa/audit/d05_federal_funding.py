"""d05 - Independent recomputation of federal_reach and tech_funding from Proactive Disclosure grants.csv.

No builder import. Checks de-duplication, program tagging, technology regexes (samples of tagged and
untagged agreements), placement via F10, the unplaced share, annual-mean arithmetic, and largest agreements.
Recipient names are printed only for organizations (never recipient_type 'P', individuals).
"""
import csv
import json
import os
import random
import re
from collections import Counter, defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PD = os.path.join(ROOT, "data", "raw", "open_canada", "432527ab-7aac-45b5-81d6-7597107a7013", "grants.csv")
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
NEAR = re.compile(r"neural|computer vision|vision par ordinateur|data science|photonic|photonique|qubit|"
                  r"\bchips?\b|puces?\b|intelligent|large language|LLM|generative|robotic", re.I)
IRAP = re.compile(r"Industrial Research Assistance|aide à la recherche industrielle", re.I)
SIF = re.compile(r"Strategic Innovation Fund|Fonds stratégique pour l'innovation", re.I)
GIC = re.compile(r"Global Innovation Cluster|Innovation Superclusters? Initiative|grappes? d'innovation|supergrappes", re.I)

csv.field_size_limit(10 ** 8)
rows_by_key = defaultdict(list)
n = 0
with open(PD, encoding="utf-8-sig", newline="") as f:
    for r in csv.DictReader(f):
        n += 1
        key = (r["owner_org"], r["ref_number"])
        text = " ".join((r["prog_name_en"], r["prog_name_fr"], r["agreement_title_en"], r["agreement_title_fr"],
                         r["description_en"], r["description_fr"]))
        prog = r["prog_name_en"] + " " + r["prog_name_fr"]
        rows_by_key[key].append({
            "amend": int(r["amendment_number"]), "adate": r["amendment_date"], "start": r["agreement_start_date"][:10],
            "end": r["agreement_end_date"][:10], "country": r["recipient_country"], "postal": r["recipient_postal_code"],
            "value": r["agreement_value"], "prog_en": r["prog_name_en"], "org": r["owner_org"],
            "rtype": r["recipient_type"], "name": r["recipient_legal_name"] if r["recipient_type"] != "P" else "(individual)",
            "agr": r["agreement_number"], "title": (r["agreement_title_en"] or r["agreement_title_fr"])[:110],
            "tags": sorted({k for k, rx in (("ai", AI), ("quantum", QU), ("semiconductors", SC)) if rx.search(text)}
                           | ({"ai"} if AIC.search(text) else set())),
            "acronym_only": bool(AIC.search(text)) and not AI.search(text),
            "near": bool(NEAR.search(text)),
            "reach": sorted(k for k, rx in (("irap", IRAP), ("sif", SIF), ("gic", GIC)) if rx.search(prog)),
            "reach_builder": sorted(k for k, rx in (("irap", re.compile(r"Industrial Research Assistance Program", re.I)),
                                                    ("sif", re.compile(r"Strategic Innovation Fund", re.I)),
                                                    ("gic", re.compile(r"Global Innovation Cluster|Innovation Superclusters? Initiative", re.I)))
                                    if rx.search(prog)),
            "snippet": text[:160].replace("\n", " "),
        })
say(f"rows {n:,}; distinct (owner_org, ref_number) {len(rows_by_key):,}")

# ---------------------------------------------------------------- de-duplication
ties = tie_diff = 0
latest = {}
for key, rs in rows_by_key.items():
    mx = max(x["amend"] for x in rs)
    top = [x for x in rs if x["amend"] == mx]
    if len(top) > 1:
        ties += 1
        if len({x["value"] for x in top}) > 1:
            tie_diff += 1
    latest[key] = top[-1]  # builder keeps the last row among equal amendment numbers (>=)
multi_agr = sum(1 for rs in rows_by_key.values() if len({(x["agr"], x["name"]) for x in rs}) > 1)
say(f"keys with tied max amendment rows {ties:,} (with differing values {tie_diff:,}); keys whose rows name "
    f">1 (agreement_number, recipient) {multi_agr:,}")
# does a lower amendment ever carry a later amendment_date than the max amendment?
order_conflict = sum(1 for rs in rows_by_key.values() if len(rs) > 1 and
                     max(rs, key=lambda x: x["amend"])["adate"] < max(x["adate"] for x in rs))
say(f"keys where the highest amendment number is not the latest amendment_date: {order_conflict:,}")

# ---------------------------------------------------------------- tagging, window, placement
POSTAL = re.compile(r"^([A-Z]\d[A-Z])\s?\d[A-Z]\d$")
fw = json.load(open(os.path.join(ROOT, "data", "processed", "fsa", "fsa_weights.json"), encoding="utf-8"))
acc = {lvl: defaultdict(lambda: defaultdict(float)) for lvl in ("cma", "er")}
aud = defaultdict(float)
unplaced_why = defaultdict(float); unplaced_fsa = Counter()
tagged_rows, untagged_near = [], []
big = []
neg = 0
prog_counter = Counter(); prog_unmatched = Counter()
for key, x in latest.items():
    if not ("2021-04-01" <= x["start"] <= "2025-03-31"):
        continue
    try:
        d = float(x["value"])
    except ValueError:
        aud["bad_value"] += 1
        continue
    if x["reach_builder"]:
        prog_counter[(tuple(x["reach_builder"]), x["prog_en"][:70])] += d
    if x["reach"] != x["reach_builder"]:
        prog_unmatched[(x["prog_en"][:80], tuple(x["reach"]))] += d
    if not x["tags"] and not x["reach_builder"]:
        if x["near"]:
            untagged_near.append(x)
        continue
    if d < 0:
        neg += 1
    if x["tags"]:
        tagged_rows.append(x)
    aud["agreements_tagged"] += 1
    aud["dollars_tagged"] += d
    big.append((d, x))
    m = POSTAL.match((x["postal"] or "").strip().upper())
    w = fw.get(m.group(1)) if m and (x["country"] or "CA") == "CA" else None
    if w is None:
        why = ("foreign" if (x["country"] or "CA") != "CA" else "no/invalid postal" if not m else "FSA not in weights")
        unplaced_why[why] += d
        if m and why == "FSA not in weights":
            unplaced_fsa[m.group(1)] += d
        aud["dollars_not_placed"] += d
        continue
    aud["dollars_placed"] += d
    for lvl in ("cma", "er"):
        for uid, s in w[lvl].items():
            row = acc[lvl][uid]
            for a in x["tags"]:
                row[a] += d * s
            if x["tags"]:
                row["tech_total"] += d * s
            for k in x["reach_builder"]:
                row[k] += d * s
            if x["reach_builder"]:
                row["reach_total"] += d * s
                row["reach_agreements"] += s
say(f"audit recomputed: { {k: round(v, 1) for k, v in aud.items()} }; placed share "
    f"{aud['dollars_placed'] / aud['dollars_tagged']:.4f}; negative-value agreements {neg}")
say("unplaced dollars by reason:", {k: f"${v / 1e6:,.1f}M" for k, v in unplaced_why.items()})
say("unplaced FSAs (top, $M):", [(k, round(v / 1e6, 1)) for k, v in unplaced_fsa.most_common(10)])
say("reach programmes matched ($M, all placed+unplaced):",
    [(k, round(v / 1e6, 1)) for k, v in sorted(prog_counter.items(), key=lambda kv: -kv[1])[:14]])
say("programme names my broader EN/FR regex adds ($M):",
    [(k, round(v / 1e6, 1)) for k, v in sorted(prog_unmatched.items(), key=lambda kv: -kv[1])[:10]])

stored = json.load(open(os.path.join(ROOT, "data", "processed", "inputs", "federal_funding.json"), encoding="utf-8"))
mx = 0.0
for lvl in ("cma", "er"):
    for uid, row in acc[lvl].items():
        s = stored[lvl].get(uid, {})
        for k, v in row.items():
            ref = round(v, 2) if k == "reach_agreements" else round(v / 4, 2)
            mx = max(mx, abs(s.get(k, 0) - ref))
say(f"all units vs federal_funding.json: max abs difference {mx:.3f} (dollars per year / agreements)")

# ---------------------------------------------------------------- largest agreements
big.sort(key=lambda t: -t[0])
say("\n## 15 largest tagged agreements in window (latest amendment)")
for d, x in big[:15]:
    m = POSTAL.match((x["postal"] or "").strip().upper())
    w = fw.get(m.group(1)) if m else None
    say(f"  ${d / 1e6:,.1f}M {x['prog_en'][:45]} | {x['name'][:45]} | FSA {m.group(1) if m else x['postal']} -> "
        f"cma {w['cma'] if w else None} | tags {x['tags']} reach {x['reach_builder']}")

# ---------------------------------------------------------------- samples
random.seed(20261203)
say("\n## Sample of 40 tech-tagged agreements (tag, acronym-only?, title / text start)")
for x in random.sample(tagged_rows, 40):
    say(f"  {x['tags']} acr={x['acronym_only']} | {x['prog_en'][:40]} | {x['title'][:90]} || {x['snippet'][:120]}")
acr = [x for x in tagged_rows if x["acronym_only"]]
say(f"\nacronym-only AI tags: {len(acr)} agreements, ${sum(float(x['value']) for x in acr) / 1e6:,.1f}M; sample 15:")
for x in random.sample(acr, min(15, len(acr))):
    i = (x["snippet"])
    say(f"  {x['prog_en'][:40]} | {x['title'][:100]}")
say(f"\n## Sample of 40 untagged in-window agreements that mention a near-miss technology word "
    f"({len(untagged_near):,} such agreements, ${sum(float(x['value'] or 0) for x in untagged_near) / 1e6:,.1f}M)")
for x in random.sample(untagged_near, 40):
    say(f"  {x['prog_en'][:40]} | {x['title'][:110]}")

# ---------------------------------------------------------------- per capita vs bundle
reg = json.load(open(os.path.join(ROOT, "web", "public", "data", "regions.json"), encoding="utf-8"))
say("\n## Per-capita hand check (annual mean / population 2025 from the bundle's population metric)")
for lvl, u in [("cma", x) for x in ("535", "462", "505", "933", "705", "205", "541", "825")] + \
              [("er", x) for x in ("4720", "2440", "1210", "5920")]:
    rr = next((r for r in reg[lvl] if r["id"] == u), None)
    if not rr:
        continue
    p25 = rr["metrics"]["population"]["value"]
    row = acc[lvl].get(u, {})
    say(f"  {lvl} {u} {rr['name']}: reach mine {round(row.get('reach_total', 0) / 4 / p25, 2)} vs bundle "
        f"{rr['metrics']['federal_reach'].get('value')} ({rr['metrics']['federal_reach'].get('year')}); tech mine "
        f"{round(row.get('tech_total', 0) / 4 / p25, 2)} vs bundle {rr['metrics']['tech_funding_per_capita'].get('value')}; "
        f"agreements {round(row.get('reach_agreements', 0), 1)}")
for lvl in ("cma", "er"):
    st = Counter(r["metrics"].get("federal_reach", {}).get("status") for r in reg[lvl])
    st2 = Counter(r["metrics"].get("tech_funding_per_capita", {}).get("status") for r in reg[lvl])
    zeros = [(r["id"], r["name"]) for r in reg[lvl] if r["metrics"].get("tech_funding_per_capita", {}).get("value") == 0
             or r["metrics"].get("federal_reach", {}).get("value") == 0]
    say(f"  {lvl}: federal_reach statuses {dict(st)}; tech statuses {dict(st2)}; zero values {zeros[:12]} (n={len(zeros)})")
    top = sorted(((r["metrics"]["federal_reach"]["value"], r["name"]) for r in reg[lvl]
                  if r["metrics"].get("federal_reach", {}).get("status") == "ok"), reverse=True)[:6]
    say(f"  {lvl}: top federal_reach {top}")

with open(os.path.join(os.path.dirname(__file__), "d05_federal_funding.out.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(out_lines) + "\n")
