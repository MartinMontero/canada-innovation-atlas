"""e03 - Patents & IP re-check after the M1-M4 fixes. No builder import.

CIPO files split on '|' (no csv quoting). Placement: fsa_weights.json (F10, reproduced in d03) plus
fsa_fallback.json (checked in e02). Populations from 17-10-0148-01 / 17-10-0150-01 read directly.
Recomputes: located share; per 100k for 10 CMAs and 6 ERs (incl. Toronto with M5K); Canadian-owned share; the new
"transferred abroad after filing" share for 5+ CMAs; Toronto's rank; fractions placed in invalid or misplaced fallback
FSAs. No inventor names are printed.
Run:  .venv\\Scripts\\python -I qa\\audit\\e03_patents.py <repo root>
"""
import csv
import io
import json
import os
import re
import sys
import zipfile
from collections import defaultdict

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
CIPO = os.path.join(ROOT, "data", "raw", "cipo")
out_lines = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    out_lines.append(s)


def lines(name):
    with zipfile.ZipFile(os.path.join(CIPO, name)) as z, z.open(z.infolist()[0]) as fh:
        it = io.TextIOWrapper(fh, encoding="utf-8", newline="")
        head = next(it).rstrip("\r\n").split("|")
        for ln in it:
            row = ln.rstrip("\r\n").split("|")
            if len(row) == len(head):
                yield row


filed = set()
for part in ("PT_main_1_to_2000000_2024-10-11.zip", "PT_main_2000001_to_4000000_2024-10-11.zip"):
    for r in lines(part):
        if r[1][:4].isdigit() and 2017 <= int(r[1][:4]) <= 2021:
            filed.add(r[0])
inv, own_cur, appl = defaultdict(list), defaultdict(set), defaultdict(set)
for part in ("PT_interested_party_1_to_2000000_2024-10-11.zip", "PT_interested_party_2000001_to_4000000_2024-10-11.zip"):
    for r in lines(part):
        if r[0] not in filed:
            continue
        if r[3] == "INVT":
            inv[r[0]].append((r[17], r[16]))
        elif r[3] == "OWNR" and r[6] in ("NULL", ""):
            own_cur[r[0]].add(r[17])
        elif r[3] == "APPL":
            appl[r[0]].add(r[17])

POSTAL = re.compile(r"^([A-Z]\d[A-Z])\s?\d[A-Z]\d$")
fw = json.load(open(os.path.join(ROOT, "data", "processed", "fsa", "fsa_weights.json"), encoding="utf-8"))
fb = json.load(open(os.path.join(ROOT, "data", "processed", "fsa", "fsa_fallback.json"), encoding="utf-8"))
BADL = set("DFIOQU")


def run(weights):
    acc = {"cma": defaultdict(lambda: [0.0] * 4), "er": defaultdict(lambda: [0.0] * 4)}
    tot = loc = 0.0
    by_fsa = defaultdict(float)
    n_app = n_ca_appl = n_moved = 0
    for pn, people in inv.items():
        ca = [p for p in people if p[0] == "CA"]
        if not ca:
            continue
        n_app += 1
        own = own_cur.get(pn) or appl.get(pn) or set()
        ret = "CA" in own
        fca = "CA" in appl.get(pn, set())
        moved = fca and not ret
        n_ca_appl += fca
        n_moved += moved
        frac = 1 / len(people)
        for _c, postal in ca:
            tot += frac
            m = POSTAL.match(postal.strip().upper())
            w = weights.get(m.group(1)) if m else None
            if w is None:
                continue
            loc += frac
            by_fsa[m.group(1)] += frac
            for lvl in ("cma", "er"):
                for u, s in w[lvl].items():
                    a = acc[lvl][u]
                    a[0] += frac * s
                    a[1] += frac * s * ret
                    a[2] += frac * s * fca
                    a[3] += frac * s * moved
    return acc, tot, loc, by_fsa, n_app, n_ca_appl, n_moved


acc0, tot, loc0, _, _, _, _ = run(fw)
acc, tot, loc, by_fsa, n_app, n_ca_appl, n_moved = run({**fb, **fw})
say(f"Canadian-inventor fractions {tot:,.1f}; located F10 only {loc0:,.1f} ({100 * loc0 / tot:.2f}%); "
    f"with fallback {loc:,.1f} ({100 * loc / tot:.2f}%); by fallback {loc - loc0:,.1f}")
say(f"applications with a Canadian inventor {n_app:,}; with a Canadian applicant {n_ca_appl:,}; "
    f"Canadian applicant now no Canadian owner {n_moved:,} ({100 * n_moved / n_ca_appl:.2f}%)")
aud = json.load(open(os.path.join(ROOT, "data", "processed", "inputs", "patents_audit.json"), encoding="utf-8"))
say("patents_audit.json:", {k: aud[k] for k in ("fractions_located", "fractions_located_by_fallback", "located_share",
                                                  "transferred_abroad_after_filing", "transferred_share_of_canadian_applicant")})
fbf = sorted(((v, f) for f, v in by_fsa.items() if f in fb), reverse=True)
say("fractions placed by fallback, largest:", [(f, round(v, 1)) for v, f in fbf[:10]])
bad = sum(v for v, f in fbf if set(f) & BADL)
say(f"fractions placed in FSAs with lettering Canada Post never uses: {bad:.1f}; P2C (Sudbury placed outside its CMA) "
    f"{by_fsa.get('P2C', 0):.2f}; B7E ('Richmond', placed in Cape Breton) {by_fsa.get('B7E', 0):.2f}")

stored = json.load(open(os.path.join(ROOT, "data", "processed", "inputs", "patents.json"), encoding="utf-8"))
mx = [0.0, 0.0, 0.0]
for lvl in ("cma", "er"):
    for u, (p, r, a, t) in acc[lvl].items():
        s = stored[lvl].get(u)
        if s is None:
            say("  missing", lvl, u)
            continue
        mx[0] = max(mx[0], abs(s["patents_total"] - p))
        mx[1] = max(mx[1], abs((s["retained_share"] or 0) - (r / p if p else 0)))
        mx[2] = max(mx[2], abs((s["transferred_share"] or 0) - (t / a if a else 0)))
say(f"every unit vs patents.json: max |patents_total| diff {mx[0]:.4f}; |retained_share| {mx[1]:.5f}; "
    f"|transferred_share| {mx[2]:.5f}")


def pop(pid8, t, n):
    z = zipfile.ZipFile(os.path.join(ROOT, "data", "raw", "statcan", f"{pid8}-eng.zip"))
    name = [x for x in z.namelist() if not x.endswith("MetaData.csv")][0]
    out = {}
    for r in csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig")):
        if (r["REF_DATE"] == "2021" and r["DGUID"][4:9] in t and r["Gender"] == "Total - gender"
                and r["Age group"] == "All ages" and r["VALUE"]):
            out[r["DGUID"][-n:]] = float(r["VALUE"])
    return out


pc, pe = pop("17100148", ("S0503", "S0504"), 3), pop("17100150", ("S0500",), 4)
reg = json.load(open(os.path.join(ROOT, "web", "public", "data", "regions.json"), encoding="utf-8"))
say("\n## per 100k per year, Canadian-owned share, transferred abroad (mine / bundle)")
for lvl, ids in (("cma", ("535", "462", "505", "933", "825", "835", "602", "541", "421", "550", "580", "995")),
                 ("er", ("3530", "2440", "5920", "4830", "6110", "3550"))):
    den = pc if lvl == "cma" else pe
    for u in ids:
        p, r, a, t = acc[lvl].get(u, [0] * 4)
        x = next(y for y in reg[lvl] if y["id"] == u)["metrics"]
        mine = round(1e5 * p / 5 / den[u], 2)
        f10 = round(1e5 * acc0[lvl].get(u, [0])[0] / 5 / den[u], 2)
        say(f"  {lvl} {u} {next(y for y in reg[lvl] if y['id'] == u)['name'][:30]}: per100k mine {mine} (F10 only {f10}) / "
            f"bundle {x['patents_per_100k'].get('value')}; owned mine {round(100 * r / p, 1) if p >= 20 else 'NA'} / "
            f"{x['ip_retention_pct'].get('value')}; transferred mine {round(100 * t / a, 1) if a >= 20 else 'NA'} / "
            f"{x['ip_transferred_abroad_pct'].get('value')} [{x['ip_transferred_abroad_pct'].get('status')}]")
peers = [y for y in reg["cma"] if y.get("peer_set")]
rank = sorted(peers, key=lambda y: -(y["metrics"]["patents_per_100k"].get("value") or -1))
say("Toronto rank among peer CMAs on patents_per_100k (bundle):",
    1 + [y["id"] for y in rank].index("535"), "of", len(rank), "; neighbours",
    [(y["name"][:12], y["metrics"]["patents_per_100k"]["value"]) for y in rank[6:12]])
tr = [y["metrics"].get("ip_transferred_abroad_pct", {}) for y in reg["cma"] + reg["er"]]
say("ip_transferred_abroad_pct statuses:", {s: sum(1 for x in tr if x.get("status") == s) for s in {x.get("status") for x in tr}},
    "; range among ok:", min(x["value"] for x in tr if x.get("status") == "ok"), "-",
    max(x["value"] for x in tr if x.get("status") == "ok"))
small = sorted((acc["cma"].get(y["id"], [0])[0], y["name"], y["metrics"]["patents_per_100k"].get("value"),
                y["metrics"]["patents_per_100k"].get("status")) for y in reg["cma"])[:4]
say("smallest CMA/CA bases (5-yr fractional total, name, per100k, status) [m4]:", [(round(a, 2), b, c, d) for a, b, c, d in small])

with open(os.path.join(ROOT, "qa", "audit", "e03_patents.out.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(out_lines) + "\n")
