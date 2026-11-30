"""OpenAlex works / top-10% works 2021-2025 by CMA/CA via point-in-polygon of institution lat/lon.
Quantifies lineage (parent+child) double counting exactly, and flags co-authorship double counting."""
import json, os, ast, collections
from common import RAW, REGIONS, cma_index, locate, population

rows = json.load(open(os.path.join(RAW, "openalex", "institution_counts_2021_2025.json"), encoding="utf-8"))
inst = {i["id"].rsplit("/", 1)[-1]: i for i in json.load(open(os.path.join(RAW, "openalex", "institutions_ca.json"), encoding="utf-8"))}
idx = cma_index()
pop25 = population(2025)
counted = {r["id"] for r in rows}

def lineage(iid):
    lin = inst[iid].get("lineage") or []
    if isinstance(lin, str):
        lin = ast.literal_eval(lin)
    return [x.rsplit("/", 1)[-1] for x in lin]

by = collections.defaultdict(list)
unplaced = 0; multi = 0
for r in rows:
    hits = locate(idx, r["lon"], r["lat"])
    uids = {h["CMAUID"] for h in hits}
    if len(uids) > 1: multi += 1
    if not uids: unplaced += 1
    for u in uids:
        by[u].append(r)
print(f"institutions={len(rows)} outside any CMA/CA={unplaced} in >1 CMA/CA={multi}")
nat_works = sum(r["works_2021_2025"] for r in rows)
print(f"naive national sum of institution works (double counted) = {nat_works:,}")
print()
print("region | n_inst | works_sum | top10_sum | top10_share | lineage_dup_works | works_sum_dedup_lineage | top10_dedup | pop2025 | works/100k | top10/100k | largest inst works | sum/largest")
res = {}
for name, uid in REGIONS:
    rs = by.get(uid, [])
    ids = {r["id"] for r in rs}
    # works of a counted child whose ancestor is also counted in the same region are already inside the ancestor's lineage count
    dup = [r for r in rs if any(a != r["id"] and a in ids for a in lineage(r["id"]))]
    w = sum(r["works_2021_2025"] for r in rs); t = sum(r["top10pct_works_2021_2025"] for r in rs)
    dw = sum(r["works_2021_2025"] for r in dup); dt = sum(r["top10pct_works_2021_2025"] for r in dup)
    p = pop25[uid][1]
    big = max(rs, key=lambda r: r["works_2021_2025"]) if rs else None
    res[uid] = dict(n=len(rs), works=w, top10=t, lin_dup_w=dw, lin_dup_t=dt, pop=p)
    print(f"{name} | {len(rs)} | {w:,} | {t:,} | {t/w*100 if w else 0:.1f}% | {dw:,} | {w-dw:,} | {t-dt:,} | {p:,} | {(w-dw)/p*1e5:,.0f} | {(t-dt)/p*1e5:,.0f} | {big['display_name'] if big else None} {big['works_2021_2025'] if big else 0:,} | {w/big['works_2021_2025'] if big else 0:.2f}")
    if dup:
        print("     lineage children double counted:", [(r["display_name"], r["works_2021_2025"]) for r in sorted(dup, key=lambda r: -r["works_2021_2025"])[:6]])
# coordinates that look like city centroids: many institutions sharing an identical lat/lon
c = collections.Counter((r["lat"], r["lon"]) for r in rows)
shared = [(k, v) for k, v in c.items() if v >= 5]
print("\nlat/lon pairs shared by >=5 institutions (city-centroid geocodes):", len(shared), "covering", sum(v for _, v in shared), "institutions; top:", sorted(shared, key=lambda kv: -kv[1])[:5])
# Ottawa-Gatineau: institutions per part
og = by.get("505", [])
print("Ottawa-Gatineau institutions: ON part", sum(1 for r in og if any(h['PRUID']=='35' for h in locate(idx, r['lon'], r['lat']))), " QC part", sum(1 for r in og if any(h['PRUID']=='24' for h in locate(idx, r['lon'], r['lat']))))
# Government HQ/national bodies inside Ottawa
for r in sorted(og, key=lambda r: -r["works_2021_2025"])[:12]:
    print("   OG:", r["display_name"], r["type"], r["works_2021_2025"], r["top10pct_works_2021_2025"])
json.dump(res, open(os.path.join(os.path.dirname(__file__), "a04_science.out.json"), "w"), indent=1)
