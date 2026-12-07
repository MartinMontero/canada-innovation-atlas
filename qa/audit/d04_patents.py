"""d04 - Independent recomputation of the Patents & IP layer from the CIPO zips (no builder import).

The CIPO files are pipe-delimited with no quoting, so rows are split on '|' directly (no csv module).
Populations are read from 17-10-0148-01 / 17-10-0150-01 directly. Postal areas from fsa_weights.json
(F10, checked separately in d03).
"""
import csv
import io
import json
import os
import re
import zipfile
from collections import Counter, defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CIPO = os.path.join(ROOT, "data", "raw", "cipo")
out_lines = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    out_lines.append(s)


def lines(name):
    with zipfile.ZipFile(os.path.join(CIPO, name)) as z, z.open(z.infolist()[0]) as fh:
        it = io.TextIOWrapper(fh, encoding="utf-8", errors="strict", newline="")
        head = next(it).rstrip("\r\n").split("|")
        bad = 0
        for ln in it:
            row = ln.rstrip("\r\n").split("|")
            if len(row) != len(head):
                bad += 1
                continue
            yield row
        if bad:
            say(f"  {name}: {bad} rows with wrong column count")


# ---------------------------------------------------------------- filings by year
years = Counter()
filed = {}
for part in ("PT_main_1_to_2000000_2024-10-11.zip", "PT_main_2000001_to_4000000_2024-10-11.zip"):
    for r in lines(part):
        d = r[1].strip()
        y = int(d[:4]) if d[:4].isdigit() else None
        if y and y >= 2012:
            years[y] += 1
        if y and 2017 <= y <= 2021:
            filed[r[0]] = (y, r[4])  # application type PCT / NON-PCT
say("## Filings with CIPO by filing year (main files)")
say("  " + ", ".join(f"{y}: {years[y]:,}" for y in sorted(years)))
say(f"  in window 2017-2021: {len(filed):,}; PCT share {sum(1 for v in filed.values() if v[1] == 'PCT') / len(filed):.3f}")

# ---------------------------------------------------------------- parties
inv = defaultdict(list)
own_cur = defaultdict(set)
own_any = defaultdict(list)  # (end, country)
appl = defaultdict(set)
for part in ("PT_interested_party_1_to_2000000_2024-10-11.zip",
             "PT_interested_party_2000001_to_4000000_2024-10-11.zip"):
    for r in lines(part):
        pn = r[0]
        if pn not in filed:
            continue
        kind = r[3]
        if kind == "INVT":
            inv[pn].append((r[7], r[17], r[16], r[14]))
        elif kind == "OWNR":
            own_any[pn].append((r[6], r[17]))
            if r[6] in ("NULL", ""):
                own_cur[pn].add(r[17])
        elif kind == "APPL":
            appl[pn].add(r[17])

say("\n## Parties")
say(f"in-window applications with any INVT row {len(inv):,}; with any OWNR row {len(own_any):,}; "
    f"with any APPL row {len(appl):,}")
ended = sum(1 for v in own_any.values() for e, _ in v if e not in ("NULL", ""))
say(f"OWNR rows with an end date: {ended:,}; applications whose OWNR rows ALL have end dates: "
    f"{sum(1 for p, v in own_any.items() if not own_cur.get(p)):,}")
dups = sum(1 for p, v in inv.items() if len(v) != len({x[0] for x in v}))
say(f"applications with a duplicated inventor name: {dups:,}")
ctry = Counter(c for v in own_cur.values() for c in v)
say(f"current-owner country codes (top): {ctry.most_common(8)}")

# ---------------------------------------------------------------- builder-equivalent recompute
POSTAL = re.compile(r"^([A-Z]\d[A-Z])\s?\d[A-Z]\d$")
fw = json.load(open(os.path.join(ROOT, "data", "processed", "fsa", "fsa_weights.json"), encoding="utf-8"))
acc = {"cma": defaultdict(lambda: [0.0, 0.0]), "er": defaultdict(lambda: [0.0, 0.0])}
napps = nret = nfall = nnone = 0
cfrac = located = 0.0
why = Counter(); why_frac = defaultdict(float); unk_fsa = Counter(); prov_unloc = defaultdict(lambda: [0.0, 0.0])
at_filing = Counter()
for pn, people in inv.items():
    ca = [p for p in people if p[1] == "CA"]
    if not ca:
        continue
    napps += 1
    owners = own_cur.get(pn) or set()
    if not owners:
        nfall += 1
    own = owners or appl.get(pn) or set()
    nnone += not own
    ret = "CA" in own
    nret += ret
    a_ca = "CA" in appl.get(pn, set())
    at_filing[("applicant CA" if a_ca else "applicant not CA" if appl.get(pn) else "no applicant row",
               "current CA" if ret else "current not CA")] += 1
    frac = 1 / len(people)
    for _n, _c, postal, prov in ca:
        cfrac += frac
        raw = (postal or "").strip().upper()
        m = POSTAL.match(raw)
        prov_unloc[prov][0] += frac
        if not m:
            k = "postal NULL/-1/blank" if raw in ("", "NULL", "-1") else "postal malformed"
            why[k] += 1; why_frac[k] += frac; prov_unloc[prov][1] += frac
            continue
        w = fw.get(m.group(1))
        if w is None:
            why["FSA not in weights"] += 1; why_frac["FSA not in weights"] += frac; unk_fsa[m.group(1)] += frac
            prov_unloc[prov][1] += frac
            continue
        located += frac
        for lvl in ("cma", "er"):
            for uid, s in w[lvl].items():
                acc[lvl][uid][0] += frac * s
                acc[lvl][uid][1] += frac * s * ret
say("\n## Recompute (builder's stated definition)")
say(f"applications with a Canadian inventor {napps:,}; current owner incl. CA {nret:,} ({100 * nret / napps:.1f}%); "
    f"fell back to applicants {nfall:,}; no owner and no applicant {nnone}")
say(f"Canadian-inventor fractions {cfrac:,.1f}; located {located:,.1f} ({100 * located / cfrac:.2f}%)")
say("unlocated by reason (inventor rows / fractional):", {k: (why[k], round(why_frac[k], 1)) for k in why})
say("top unknown FSAs (fractional):", [(k, round(v, 1)) for k, v in unk_fsa.most_common(12)])
say("unlocated share by inventor province code:",
    {p: f"{100 * u / t:.1f}% of {t:,.0f}" for p, (t, u) in sorted(prov_unloc.items(), key=lambda kv: -kv[1][0])[:14]})
say("retention at filing vs now (applications):", dict(at_filing))
a = at_filing
appl_ca = a[("applicant CA", "current CA")] + a[("applicant CA", "current not CA")]
say(f"  never Canadian-owned (foreign applicant, foreign current owner): {a[('applicant not CA', 'current not CA')]:,}; "
    f"Canadian applicant now foreign-owned (true post-filing leak): {a[('applicant CA', 'current not CA')]:,} "
    f"({100 * a[('applicant CA', 'current not CA')] / max(appl_ca, 1):.1f}% of Canadian-applicant filings)")

stored = json.load(open(os.path.join(ROOT, "data", "processed", "inputs", "patents.json"), encoding="utf-8"))
maxd = maxr = 0.0
for lvl in ("cma", "er"):
    for uid, (p, r) in acc[lvl].items():
        s = stored[lvl].get(uid)
        if not s:
            say(f"  missing in patents.json: {lvl} {uid}"); continue
        maxd = max(maxd, abs(s["patents_total"] - round(p, 3)))
        maxr = max(maxr, abs((s["retained_share"] or 0) - round(r / p, 4)))
    extra = set(stored[lvl]) - set(acc[lvl])
    if extra:
        say(f"  extra in patents.json {lvl}: {sorted(extra)[:10]}")
say(f"all units vs patents.json: max |patents_total diff| {maxd:.4f}, max |retained_share diff| {maxr:.5f}")


# ---------------------------------------------------------------- per 100k vs bundle
def pop(pid8, t, n):
    z = zipfile.ZipFile(os.path.join(ROOT, "data", "raw", "statcan", f"{pid8}-eng.zip"))
    name = [x for x in z.namelist() if not x.endswith("MetaData.csv")][0]
    out = {}
    for r in csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig")):
        if (r["REF_DATE"] == "2021" and r["DGUID"][4:9] in t and r["Gender"] == "Total - gender"
                and r["Age group"] == "All ages" and r["VALUE"]):
            out[r["DGUID"][-n:]] = float(r["VALUE"])
    return out


pc = pop("17100148", ("S0503", "S0504"), 3)
pe = pop("17100150", ("S0500",), 4)
reg = json.load(open(os.path.join(ROOT, "web", "public", "data", "regions.json"), encoding="utf-8"))
say("\n## Hand check per 100k (fractional applications per year / pop 2021) vs web/public/data/regions.json")
checks = [("cma", u) for u in ("535", "462", "505", "933", "825", "835", "602", "541", "421", "995")] + \
         [("er", u) for u in ("3530", "2440", "5920", "4830", "6110", "3550")]
for lvl, u in checks:
    p, r = acc[lvl].get(u, (0, 0))
    den = (pc if lvl == "cma" else pe).get(u)
    rr = next((x for x in reg[lvl] if x["id"] == u), None)
    if rr is None:
        say(f"  {lvl} {u}: not in bundle"); continue
    mm = rr["metrics"]
    v = round(1e5 * (p / 5) / den, 2) if den and p else None
    ret = round(100 * r / p, 1) if p >= 20 else "na(<20)"
    say(f"  {lvl} {u} {rr['name']}: total {p:,.1f}; mine {v} / bundle {mm['patents_per_100k'].get('value')} "
        f"[{mm['patents_per_100k'].get('status')}]; retention mine {ret} / bundle {mm['ip_retention_pct'].get('value')} "
        f"[{mm['ip_retention_pct'].get('status')}] year {mm['patents_per_100k'].get('year')}")

# value / status scan for every unit
say("\n## Status scan (bundle)")
for lvl in ("cma", "er"):
    st = Counter((x["metrics"].get("patents_per_100k", {}).get("status"),) for x in reg[lvl])
    zeros = [x["id"] for x in reg[lvl] if x["metrics"].get("patents_per_100k", {}).get("value") == 0]
    small = sorted(((acc[lvl].get(x["id"], (0, 0))[0], x["id"], x["name"], x["metrics"]["patents_per_100k"].get("value"))
                    for x in reg[lvl] if x["metrics"].get("patents_per_100k", {}).get("status") == "ok"))[:6]
    rets = sorted((x["metrics"]["ip_retention_pct"]["value"], x["name"]) for x in reg[lvl]
                  if x["metrics"].get("ip_retention_pct", {}).get("status") == "ok")
    say(f"  {lvl}: statuses {dict(st)}; zero values {zeros}; smallest bases (total, id, name, per100k) {small}")
    say(f"  {lvl}: retention range {rets[:3]} ... {rets[-3:]}; n={len(rets)}")

with open(os.path.join(os.path.dirname(__file__), "d04_patents.out.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(out_lines) + "\n")
