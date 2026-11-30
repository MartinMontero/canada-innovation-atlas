"""c05: institutions geocoded to a province/territory/country centroid (geo.city is a province or 'Canada'),
or whose geocode lies outside the province named in geo.region. Shows which CMA/ER they land in. No network."""
import json, os, sys, collections
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
from pipeline.sources import openalex_cma as oc
from pipeline.sources.science_grants import works_2021_2025 as w
inst = json.load(open(os.path.join(ROOT, "data/raw/openalex/institutions_ca.json"), encoding="utf-8"))
by_id = {oc.short(i): i for i in inst}
cma, names = oc.assign_cmas(inst)
er, ern = oc.assign_ers(inst)
C = json.load(open(os.path.join(ROOT, "data/raw/openalex/cma_distinct_works_2021_2025.json"), encoding="utf-8"))
excl = set(C["government_excluded"]) | set(C["umbrellas_excluded"])
PROVS = {"Newfoundland and Labrador", "Prince Edward Island", "Nova Scotia", "New Brunswick", "Quebec", "Québec", "Ontario",
         "Manitoba", "Saskatchewan", "Alberta", "British Columbia", "Yukon", "Northwest Territories", "Nunavut", "Canada"}
# Provincial centroid geonames ids seen in data: count lat/lon duplicates shared by many institutions
pts = collections.Counter(((i.get("geo") or {}).get("latitude"), (i.get("geo") or {}).get("longitude")) for i in inst)
print("== geo.city is a province/territory/country name ==")
tot = collections.Counter()
for k, i in sorted(by_id.items(), key=lambda x: -w(x[1])):
    g = i.get("geo") or {}
    if g.get("city") in PROVS and w(i) > 0:
        tot[ern[er[k]]["name"] if er[k] else None] += 0 if k in excl else w(i)
        print(f"  {k:12s} {w(i):5d} {i['type']:10s} {i['display_name'][:55]:55s} city={g.get('city')!s:20s} -> CMA {names[cma[k]]['name'] if cma[k] else None} | ER {ern[er[k]]['name'] if er[k] else None}{' EXCL' if k in excl else ''}")
print("\nworks counted in ERs via centroid geocodes:", dict(tot))
print("\n== coordinates shared by >= 5 institutions (likely centroid/HQ defaults) ==")
for (la, lo), n in pts.most_common(12):
    if n < 5: break
    ks = [k for k, i in by_id.items() if (i.get("geo") or {}).get("latitude") == la and (i.get("geo") or {}).get("longitude") == lo]
    print(f"  ({la},{lo}) n={n} works={sum(w(by_id[k]) for k in ks)} city={by_id[ks[0]]['geo'].get('city')} ER={ern[er[ks[0]]]['name'] if er[ks[0]] else None}")
