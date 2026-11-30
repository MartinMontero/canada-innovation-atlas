"""c02: N1 audit - every type==government institution, its treatment, and works per CMA.

Also lists non-government-typed bodies that look governmental or province-wide
(possible false negatives), and the largest excluded bodies (possible false positives).
No network.
"""
import json, os, re, sys, collections
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
from pipeline.sources import openalex_cma as oc
from pipeline.sources.science_grants import works_2021_2025 as w

inst = json.load(open(os.path.join(ROOT, "data/raw/openalex/institutions_ca.json"), encoding="utf-8"))
by_id = {oc.short(i): i for i in inst}
cma, names = oc.assign_cmas(inst)
gov = oc.government_excluded(by_id, cma, names)
umb = oc.umbrellas(by_id, cma)
nm = lambda c: names[c]["name"] if c else "(outside CMA/CA)"

govt = [k for k, i in by_id.items() if i.get("type") == "government"]
print(f"type==government records: {len(govt)}; with 2021-25 works>0: {sum(1 for k in govt if w(by_id[k])>0)}")
print(f"excluded: {len(gov)} records, {sum(w(by_id[k]) for k in gov)} own works "
      f"(roots {sum(1 for v in gov.values() if v['reason']=='jurisdiction root')}, capital {sum(1 for v in gov.values() if v['reason']!='jurisdiction root')})")
kept = [k for k in govt if k not in gov]
print(f"kept (government, not capital, not root): {len(kept)} records, {sum(w(by_id[k]) for k in kept)} own works")

print("\n== Excluded government own works by geocoded CMA/CA ==")
agg = collections.Counter(); cnt = collections.Counter()
for k in gov:
    agg[nm(cma[k])] += w(by_id[k]); cnt[nm(cma[k])] += 1
for c, v in agg.most_common():
    print(f"  {c:40s} records={cnt[c]:4d} own_works={v:7d}")

print("\n== Top 60 excluded government records by own works ==")
for k in sorted(gov, key=lambda k: -w(by_id[k]))[:60]:
    g = by_id[k].get("geo") or {}
    print(f"  {k:12s} {w(by_id[k]):6d}  {by_id[k]['display_name'][:62]:62s} {g.get('city')} -> {nm(cma[k])} [{gov[k]['reason']}]")

print("\n== Kept government records (works>0) by CMA ==")
agg2 = collections.defaultdict(list)
for k in kept:
    if w(by_id[k]) > 0:
        agg2[nm(cma[k])].append(k)
for c, ks in sorted(agg2.items(), key=lambda x: -sum(w(by_id[k]) for k in x[1])):
    print(f"  {c:40s} records={len(ks):3d} own_works={sum(w(by_id[k]) for k in ks):6d}")
    for k in sorted(ks, key=lambda k: -w(by_id[k]))[:6]:
        print(f"      {w(by_id[k]):6d} {by_id[k]['display_name'][:70]} ({(by_id[k].get('geo') or {}).get('city')})")

print("\n== Possible false negatives: non-government-typed records with governmental / province-wide names (works>=100) ==")
pat = re.compile(r"(Health Services|Health Authority|Alberta Health|Ontario Health|Public Health|Santé publique|Ministry|Ministère|"
                 r"Government|Gouvernement|Agency|Agence|Provincial|Province|Institut national|National Research|Canada$|"
                 r"Hydro|Cancer Care|Cancer Agency|BC Cancer|Shared Health|Saskatchewan Health|Nova Scotia Health|"
                 r"Health PEI|Eastern Health|Horizon|Vitalit|ICES|Statistics|Commission)", re.I)
for k, i in sorted(by_id.items(), key=lambda x: -w(x[1])):
    if i.get("type") != "government" and w(i) >= 100 and pat.search(i["display_name"] or ""):
        print(f"  {k:12s} {w(i):6d} {i.get('type'):10s} {i['display_name'][:65]:65s} -> {nm(cma[k])}{' [umbrella-excl]' if k in umb else ''}")

print("\n== Government-typed records outside any CMA/CA (no effect on CMA, may affect ER) ==")
out = [k for k in kept if not cma[k] and w(by_id[k]) > 0]
print(f"  {len(out)} records, {sum(w(by_id[k]) for k in out)} works")

print("\n== Specific cases ==")
for q in ["Canadian Space Agency", "Nova Scotia Health", "National Microbiology", "Public Health Agency of Canada",
          "Bedford Institute", "Herzberg", "Institute of Ocean Sciences", "Pacific Forestry", "Northern Forestry",
          "Atlantic Forestry", "Laurentian Forestry", "Institut national de santé publique", "Public Health Ontario",
          "Alberta Health Services", "Provincial Health Services", "Shared Health", "Saskatchewan Health Authority",
          "Health Sciences North", "Ontario Ministry", "Royal Tyrrell", "Royal BC Museum", "Canadian Museum of Nature",
          "Canadian Light Source", "TRIUMF", "Atomic Energy", "Canadian Nuclear Laboratories", "Défense", "Defence Research",
          "St. Andrews Biological", "Northwest Atlantic Fisheries", "Maurice Lamontagne", "Pacific Biological",
          "Gulf Fisheries", "Freshwater Institute", "Agriculture and Agri-Food", "National Research Council",
          "Natural Resources Canada", "Environment and Climate Change", "Fisheries and Oceans", "Health Canada",
          "Statistics Canada", "Geological Survey", "Canadian Forest Service", "Canadian Food Inspection", "City of",
          "Toronto Public Health", "Ville de", "Eastern Health", "Health PEI", "Ontario Health", "Alberta Innovates"]:
    hits = [k for k, i in by_id.items() if q.lower() in (i["display_name"] or "").lower() and w(i) > 0]
    for k in sorted(hits, key=lambda k: -w(by_id[k]))[:8]:
        i = by_id[k]; st = "GOV-EXCL" if k in gov else ("UMB-EXCL" if k in umb else "kept")
        print(f"  [{q[:22]:22s}] {k:12s} {w(i):6d} {i.get('type'):11s} {i['display_name'][:60]:60s} {(i.get('geo') or {}).get('city')} -> {nm(cma[k])} {st}")
