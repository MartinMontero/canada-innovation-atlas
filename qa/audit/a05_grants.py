"""Tri-council grants 2021-2025 by CMA.

Route A (postal code): Proactive Disclosure tri-council rows (extracted by a03 to argv[1]/pd_tricouncil.csv);
  keep the latest amendment per (owner_org, ref_number); agreement_start_date in fiscal 2021-22..2025-26;
  FSA = first 3 chars of recipient_postal_code; FSA -> CMA/CA by the FSA polygon's representative point
  in cma_ca_2021.geojson.
Route B (council files): NSERC FY2021-2025, SSHRC FY2021-2024, CIHR 2021-22..2025-26 payments by institution;
  institution -> FSA via the modal PD postal code of that recipient_legal_name (exact, case-folded name match).
Usage: python a05_grants.py <dir containing pd_tricouncil.csv>
"""
import csv
import collections
import io
import json
import os
import re
import sys

from shapely.geometry import shape
from shapely.validation import make_valid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import RAW, REGIONS, cma_index, locate, population  # noqa: E402
import xlsx_lite  # noqa: E402

pd_path = os.path.join(sys.argv[1], "pd_tricouncil.csv")
idx = cma_index()
fsa_feats = json.load(open(os.path.join(RAW, "boundaries", "fsa_2021.geojson"), encoding="utf-8"))["features"]
fsa2cma = {}
for f in fsa_feats:
    rp = make_valid(shape(f["geometry"])).representative_point()
    h = locate(idx, rp.x, rp.y)
    fsa2cma[f["properties"]["CFSAUID"]] = h[0]["CMAUID"] if h else None
pop = population(2025)


def fsa_of(pc):
    return re.sub(r"\s", "", (pc or "").upper())[:3]


def fy_ok(d):  # agreement start in fiscal 2021-22 .. 2025-26
    return "2021-04-01" <= (d or "")[:10] <= "2026-03-31"


# ---------- Route A ----------
latest = {}
raw_rows = 0
naive = collections.defaultdict(float)
with open(pd_path, encoding="utf-8") as fh:
    for r in csv.DictReader(fh):
        raw_rows += 1
        k = (r["owner_org"], r["ref_number"])
        try:
            a = int(float(r["amendment_number"] or 0))
        except ValueError:
            a = 0
        if k not in latest or a >= latest[k][0]:
            latest[k] = (a, r)
        if fy_ok(r["agreement_start_date"]):
            try:
                naive[r["owner_org"]] += float(r["agreement_value"] or 0)
            except ValueError:
                pass
print(f"PD tri-council rows {raw_rows:,}; unique (org, ref_number) {len(latest):,}; amendment rows collapsed {raw_rows - len(latest):,}")

A = collections.defaultdict(lambda: collections.defaultdict(float))
nofsa = collections.Counter()
tot = collections.Counter()
outside = collections.Counter()
vals = []
neg = 0
for (org, _), (a, r) in latest.items():
    if not fy_ok(r["agreement_start_date"]):
        continue
    try:
        v = float(r["agreement_value"] or 0)
    except ValueError:
        continue
    if v < 0:
        neg += 1
    vals.append(v)
    tot[org] += v
    pc = fsa_of(r["recipient_postal_code"])
    if pc not in fsa2cma:
        nofsa[org] += v
        continue
    c = fsa2cma[pc]
    if c:
        A[c][org] += v
    else:
        outside[org] += v
vals.sort()
print(f"agreement_value: n={len(vals):,} median=${vals[len(vals) // 2]:,.0f} max=${vals[-1]:,.0f} negative={neg}")
for org in sorted(tot):
    print(f"  {org}: latest-amendment total ${tot[org] / 1e6:,.1f}M; naive sum over all amendment rows ${naive[org] / 1e6:,.1f}M; "
          f"no matching FSA ${nofsa[org] / 1e6:,.1f}M; FSA outside any CMA/CA ${outside[org] / 1e6:,.1f}M")

# ---------- Route B ----------
name2fsa = collections.defaultdict(collections.Counter)
for (org, _), (a, r) in latest.items():
    pc = fsa_of(r["recipient_postal_code"])
    if pc in fsa2cma:
        for n in (r["recipient_legal_name"], r["research_organization_name"]):
            if n:
                name2fsa[n.strip().casefold()][pc] += 1


def inst_cma(name):
    c = name2fsa.get((name or "").strip().casefold())
    return fsa2cma.get(c.most_common(1)[0][0]) if c else "UNMATCHED"


def read_csv_any(p):
    b = open(p, "rb").read()
    try:
        t, enc = b.decode("utf-8-sig"), "utf-8"
    except UnicodeDecodeError:
        t, enc = b.decode("cp1252"), "cp1252"
    return enc, list(csv.DictReader(io.StringIO(t)))


B = collections.defaultdict(lambda: collections.defaultdict(float))
unmatched = collections.Counter()
council_tot = collections.Counter()
hq = collections.Counter()
encodings = {}
D = os.path.join(RAW, "open_canada")
for y in range(2021, 2026):
    f = f"NSERC_FY{y}_Expenditures.csv"
    enc, rows = read_csv_any(os.path.join(D, "c1b0f627-8c29-427c-ab73-33968ad9176e", f))
    encodings[f] = enc
    for r in rows:
        v = float(r["AwardAmount"] or 0)
        council_tot["NSERC"] += v
        inst = r["Institution-Établissement"]
        if "Natural Sciences and Engineering" in inst:
            hq["NSERC"] += v
        c = inst_cma(inst)
        if c == "UNMATCHED":
            unmatched["NSERC"] += v
        elif c:
            B[c]["NSERC"] += v
for f in ("SSHRC_FY2021_Expenditures.csv.xls.csv", "SSHRC_FY2022_Expenditures.csv",
          "SSHRC_FY2023_Expenditures.csv", "SSHRC_FY2024_Expenditures.csv"):
    enc, rows = read_csv_any(os.path.join(D, "b4e2b302-9bc6-4b33-b880-6496f8cef0f1", f))
    encodings[f] = enc
    for r in rows:
        v = float(r["Amount-Montant"] or 0)
        council_tot["SSHRC"] += v
        c = inst_cma(r["Institution"])
        if c == "UNMATCHED":
            unmatched["SSHRC"] += v
        elif c:
            B[c]["SSHRC"] += v
CI = os.path.join(D, "49edb1d7-5cb4-4fa7-897c-515d1aad5da3")
cihr_awarded_naive = 0.0
cihr_by_fy = collections.Counter()
for fy in ("202122", "202223", "202324", "202425", "202526"):
    p = os.path.join(CI, f"cihr_investments_investissements_irsc_{fy}.xlsx")
    it = xlsx_lite.rows(p, "xl/worksheets/sheet1.xml")
    h = next(it)
    for row in it:
        d = dict(zip(h, row))
        try:
            v = float(d.get("AmountPaidFY_MontantPayeAF") or 0)
        except ValueError:
            v = 0.0
        try:
            cihr_awarded_naive += float(d.get("TotalAmountAwarded_MontantTotalAccorde") or 0)
        except ValueError:
            pass
        council_tot["CIHR"] += v
        cihr_by_fy[fy] += v
        c = inst_cma(d.get("InstitutionPaidNameEN_NomEtablissementPayeAN"))
        if c == "UNMATCHED":
            unmatched["CIHR"] += v
        elif c:
            B[c]["CIHR"] += v
print("\nFile encodings:", encodings)
print("Council-file payment totals ($M):", {k: round(v / 1e6, 1) for k, v in council_tot.items()},
      " institution not matched to a PD postal code ($M):", {k: round(v / 1e6, 1) for k, v in unmatched.items()})
print("CIHR AmountPaidFY by fiscal year ($M):", {k: round(v / 1e6, 1) for k, v in cihr_by_fy.items()})
print(f"CIHR sum of TotalAmountAwarded across FY files (wrong if used; multi-counts multi-year grants): ${cihr_awarded_naive / 1e6:,.1f}M")
print(f"NSERC rows booked to NSERC itself (HQ, Ottawa): ${hq['NSERC'] / 1e6:,.1f}M")

print("\nregion | A: PD agreement value NSERC/SSHRC/CIHR $M | A total $M | A $/cap | B: council payments NSERC/SSHRC/CIHR $M | B total $M | B $/cap")
out = {}
for n, u in REGIONS:
    a = A.get(u, {})
    b = B.get(u, {})
    p = pop[u][1]
    at, bt = sum(a.values()), sum(b.values())
    out[u] = dict(A=dict(a), B=dict(b), pop=p)
    print(f"{n} | {a.get('nserc-crsng', 0) / 1e6:,.1f} / {a.get('sshrc-crsh', 0) / 1e6:,.1f} / {a.get('cihr-irsc', 0) / 1e6:,.1f} | "
          f"{at / 1e6:,.1f} | {at / p:,.0f} | {b.get('NSERC', 0) / 1e6:,.1f} / {b.get('SSHRC', 0) / 1e6:,.1f} / {b.get('CIHR', 0) / 1e6:,.1f} | "
          f"{bt / 1e6:,.1f} | {bt / p:,.0f}")
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "a05_grants.out.json"), "w"), indent=1)
og = [k for k, v in fsa2cma.items() if v == "505"]
print("\nFSAs mapped to Ottawa-Gatineau:", len(og), " K*:", sum(1 for k in og if k[0] == "K"), " J*:", sum(1 for k in og if k[0] == "J"))
print("FSAs whose representative point is in no CMA/CA:", sum(1 for v in fsa2cma.values() if v is None), "of", len(fsa2cma))
# SSHRC tri-agency programs inside the SSHRC file
enc, rows = read_csv_any(os.path.join(D, "b4e2b302-9bc6-4b33-b880-6496f8cef0f1", "SSHRC_FY2024_Expenditures.csv"))
progs = collections.Counter()
for r in rows:
    progs[r["Program"]] += float(r["Amount-Montant"] or 0)
print("SSHRC FY2024 top programs ($M):", [(k, round(v / 1e6, 1)) for k, v in progs.most_common(8)])
