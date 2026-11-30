"""Population (17-10-0148-01), GDP (36-10-0468-01) and employer business counts (33-10-1176-01) for the 10 audit regions.
All joins are by DGUID/SGC code, never by GEO name."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import REGIONS, statcan, population  # noqa: E402

p25, p22 = population(2025), population(2022)

# GDP 2022, millions of dollars. CMA code = last 3 digits of the CMA DGUID (S0503) or CMA part (S0505, Ottawa-Gatineau).
gdp = {}
gdp_rows = {}
scal = set()
for r in statcan("36100468"):
    scal.add((r["UOM"], r["SCALAR_FACTOR"]))
    if r["REF_DATE"] == "2022" and "S050" in r["DGUID"]:
        code = r["DGUID"][-3:]
        gdp[code] = gdp.get(code, 0) + int(r["VALUE"])
        gdp_rows.setdefault(code, []).append((r["GEO"], r["DGUID"], r["VALUE"], r["STATUS"]))
print("36-10-0468-01 UOM/scalar:", scal)

# Business counts: exact total rows of the table's own dimensions
BC_TOTAL_SIZE, BC_TOTAL_NAICS = "Total, with employees", "Total, all industries [1]"
bc = {}
labels_seen = set()
for r in statcan("33101176"):
    labels_seen.add(r["Employment size"])
    if r["Employment size"] == BC_TOTAL_SIZE and r["North American Industry Classification System (NAICS)"] == BC_TOTAL_NAICS:
        bc.setdefault(r["DGUID"], []).append((r["GEO"], r["VALUE"], r["STATUS"], r["SYMBOL"]))
assert all(len(v) == 1 for v in bc.values()), "duplicate DGUID total rows"

print("\nregion | type | pop 2025 | pop 2022 | GDP 2022 $M | GDP/cap 2022 $ (GDP*1e6/pop2022) | [wrong: GDP/pop2025] | bus. w/ employees Jun-2026 | per 1,000 pop 2025")
for name, uid in REGIONS:
    g25, v25, s25, y25 = p25[uid]
    v22 = p22[uid][1]
    is_cma = "(CMA)" in g25
    g = gdp.get(uid) if is_cma else None
    dg = f"2021S0503{uid}"
    b = bc.get(dg)
    bnote = ""
    if b is None and not is_cma:
        b = None
        bnote = "N/A (CAs not in table)"
    bv = int(b[0][1]) if b else None
    print(f"{name} | {'CMA' if is_cma else 'CA'} | {v25:,} | {v22:,} | {f'{g:,}' if g else 'N/A (CA)'} | "
          f"{f'{g*1e6/v22:,.0f}' if g else 'N/A'} | {f'{g*1e6/v25:,.0f}' if g else '-'} | {f'{bv:,}' if bv else bnote} | "
          f"{f'{bv/v25*1000:.1f}' if bv else 'N/A'}")
    if g:
        print("      GDP rows:", gdp_rows[uid])
    if b:
        print("      BC row:", dg, b)
# Whitehorse CSD (not the CA) in 33-10-1176-01
for dg, v in bc.items():
    if v[0][0] == "Whitehorse":
        print("Whitehorse CSD row (NOT the CA):", dg, v, " CSD-only per 1,000 CA pop:", round(int(v[0][1]) / p25["990"][1] * 1000, 1))
print("Employment size labels:", sorted(labels_seen))
