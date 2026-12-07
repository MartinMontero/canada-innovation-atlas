"""d08 - Are Canadian 'inventor home' postal codes really homes? Full postal codes shared by many distinct
inventors across many applications (filed 2017-2021) suggest firm or agent addresses. No names are printed."""
import io
import json
import os
import re
import zipfile
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CIPO = os.path.join(ROOT, "data", "raw", "cipo")
POSTAL = re.compile(r"^([A-Z]\d[A-Z])\s?(\d[A-Z]\d)$")


def lines(name):
    with zipfile.ZipFile(os.path.join(CIPO, name)) as z, z.open(z.infolist()[0]) as fh:
        it = io.TextIOWrapper(fh, encoding="utf-8", newline="")
        n = len(next(it).split("|"))
        for ln in it:
            r = ln.rstrip("\r\n").split("|")
            if len(r) == n:
                yield r


keep = set()
for p in ("PT_main_1_to_2000000_2024-10-11.zip", "PT_main_2000001_to_4000000_2024-10-11.zip"):
    for r in lines(p):
        y = r[1].strip()[:4]
        if y.isdigit() and 2017 <= int(y) <= 2021:
            keep.add(r[0])
inventors = defaultdict(set); apps = defaultdict(set); frac = defaultdict(float)
per_app = defaultdict(int)
rows = []
for p in ("PT_interested_party_1_to_2000000_2024-10-11.zip", "PT_interested_party_2000001_to_4000000_2024-10-11.zip"):
    for r in lines(p):
        if r[0] in keep and r[3] == "INVT":
            per_app[r[0]] += 1
            if r[17] == "CA":
                rows.append((r[0], r[7], (r[16] or "").strip().upper()))
for pn, name, pc in rows:
    m = POSTAL.match(pc)
    if not m:
        continue
    full = m.group(1) + m.group(2)
    inventors[full].add(name); apps[full].add(pn); frac[full] += 1 / per_app[pn]
fw = json.load(open(os.path.join(ROOT, "data", "processed", "fsa", "fsa_weights.json"), encoding="utf-8"))
tot = sum(frac.values())
top = sorted(frac, key=lambda k: -len(inventors[k]))[:20]
out = [f"Canadian inventor rows with a valid postal code, filed 2017-2021: total fractional {tot:,.1f}"]
for k in top:
    w = fw.get(k[:3])
    out.append(f"  {k[:3]} {k[3:]}: {len(inventors[k])} distinct inventor names, {len(apps[k])} applications, "
               f"fractional {frac[k]:.1f}; FSA in weights: {bool(w)} {w['cma'] if w else ''}")
many = [k for k in frac if len(inventors[k]) >= 10]
out.append(f"postal codes shared by >= 10 distinct inventors: {len(many)}, carrying {sum(frac[k] for k in many):,.1f} "
           f"fractional applications ({100 * sum(frac[k] for k in many) / tot:.1f}%)")
print("\n".join(out))
open(os.path.join(os.path.dirname(__file__), "d08_inventor_addresses.out.txt"), "w", encoding="utf-8").write("\n".join(out) + "\n")
