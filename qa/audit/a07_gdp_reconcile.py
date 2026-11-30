"""Independent GDP reconciliation within 36-10-0468-01 by SGC code (parent member IDs from the table metadata are
not needed: province = DGUID A0002<PRUID>; CMA rows = S0503; Ottawa-Gatineau parts = S0505 with PRUID in chars 9-10).
Also: sum of provinces/territories + enclaves vs Canada, per year 2021 and 2022."""
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import statcan  # noqa: E402

PR_OF_CMA = {}  # CMA code -> PRUID, from the 2021 boundary layer
import json  # noqa: E402
from common import RAW  # noqa: E402
for f in json.load(open(os.path.join(RAW, "boundaries", "cma_ca_2021.geojson"), encoding="utf-8"))["features"]:
    p = f["properties"]
    PR_OF_CMA.setdefault(p["CMAUID"], set()).add(p["PRUID"])

for year in ("2021", "2022"):
    prov, parts, noncma, canada, enclave = {}, collections.defaultdict(float), {}, None, 0
    for r in statcan("36100468"):
        if r["REF_DATE"] != year:
            continue
        v, d, g = float(r["VALUE"]), r["DGUID"], r["GEO"]
        if g == "Canada":
            canada = v
        elif "A0002" in d:
            prov[d[-2:]] = (g, v)
        elif d[4:9] == "S0503":
            (pr,) = PR_OF_CMA[d[-3:]]
            parts[pr] += v
        elif d[4:9] == "S0505":
            parts[d[9:11]] += v
        elif g.startswith("Non-census metropolitan areas, "):
            name = g.split(", ", 1)[1]
            noncma[name] = v
        elif g == "Canadian territorial enclaves abroad":
            enclave = v
    print(f"\n{year}:")
    for pr, (name, v) in sorted(prov.items()):
        if pr in parts:
            s = parts[pr] + noncma.get(name, 0)
            print(f"  {name}: CMA {parts[pr]:,.0f} + non-CMA {noncma.get(name, 0):,.0f} = {s:,.0f} vs province {v:,.0f}  diff {100 * (s - v) / v:+.4f}%")
        else:
            print(f"  {name}: no CMA rows (total only) {v:,.0f}")
    s = sum(v for _, v in prov.values()) + enclave
    print(f"  sum of 13 PR/T + enclaves {s:,.0f} vs Canada {canada:,.0f} diff {100 * (s - canada) / canada:+.4f}%")
