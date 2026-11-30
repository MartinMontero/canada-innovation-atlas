"""c03: N1 rank sensitivity of CMA science per 100k (local data only, no API).

Distinct works with a body included lie in [D, D + own works of the body] (co-authorship
overlap with the CMA's other members can only reduce the addition). So:
  * GOV+ : D + own works of every government record excluded in that CMA (upper bound of re-inclusion)
  * PW-  : D - own works of kept province-wide/national bodies typed non-government
           (lower bound if those were treated like their government-typed peers)
Ranks are among the 41 CMAs (peer set) on works per 100k mean 2021-25 population.
"""
import json, os, sys, collections
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
from pipeline.sources import openalex_cma as oc
from pipeline.sources.science_grants import works_2021_2025 as w

inst = json.load(open(os.path.join(ROOT, "data/raw/openalex/institutions_ca.json"), encoding="utf-8"))
by_id = {oc.short(i): i for i in inst}
cma, names = oc.assign_cmas(inst)
gov = oc.government_excluded(by_id, cma, names)
M = {r["id"]: r for r in json.load(open(os.path.join(ROOT, "data/processed/metrics/cma.json"), encoding="utf-8"))}
S = json.load(open(os.path.join(ROOT, "data/processed/scores/cma.json"), encoding="utf-8"))

G = collections.Counter()
for k in gov:
    if cma[k]: G[cma[k]] += w(by_id[k])
# province-/nation-wide bodies kept because OpenAlex does not type them "government" (c02 list)
PW = ["I126859394", "I1289530486", "I4210125326", "I23625684", "I4210099267", "I4405287348", "I4405274285",
      "I4210091762", "I898769471", "I95297979", "I4210151552", "I1317414158", "I1286141780", "I1281319737",
      "I4405276645", "I156965999", "I4210123364", "I4405286508", "I4210157128"]
P = collections.Counter()
for k in PW:
    print(f"  PW {k} {by_id[k]['display_name'][:55]:55s} type={by_id[k]['type']:10s} works={w(by_id[k]):5d} -> {names[cma[k]]['name'] if cma[k] else None}")
    if cma[k]: P[cma[k]] += w(by_id[k])

peers = {u: r for u, r in M.items() if r["peer_set"] and r["metrics"]["science_works_per_100k"]["status"] == "ok"}
def rank(vals):
    order = sorted(vals, key=lambda u: -vals[u])
    return {u: i + 1 for i, u in enumerate(order)}
pm = {u: r["metrics"]["population_mean_2021_2025"]["value"] for u, r in peers.items()}
D = {u: r["metrics"]["science_works_2021_2025"]["value"] for u, r in peers.items()}
base = {u: 1e5 * D[u] / pm[u] for u in peers}
up = {u: 1e5 * (D[u] + G[u]) / pm[u] for u in peers}
dn = {u: 1e5 * (D[u] - P[u]) / pm[u] for u in peers}
rb, ru, rd = rank(base), rank(up), rank(dn)
print(f"\npeers ranked: {len(peers)}")
print(f"{'CMA':34s} {'D':>7s} {'gov excl':>8s} {'per100k':>8s} {'rank':>4s} {'GOV+ /100k':>10s} {'rk':>3s} {'PW-':>6s} {'PW- /100k':>9s} {'rk':>3s}")
for u in sorted(peers, key=lambda u: rb[u]):
    print(f"{peers[u]['name'][:34]:34s} {D[u]:7d} {G[u]:8d} {base[u]:8.0f} {rb[u]:4d} {up[u]:10.0f} {ru[u]:3d} {P[u]:6d} {dn[u]:9.0f} {rd[u]:3d}")
mx = max(peers, key=lambda u: abs(ru[u] - rb[u]))
print(f"\nlargest GOV+ rank move: {peers[mx]['name']} {rb[mx]} -> {ru[mx]}")
mx2 = max(peers, key=lambda u: abs(rd[u] - rb[u]))
print(f"largest PW- rank move: {peers[mx2]['name']} {rb[mx2]} -> {rd[mx2]}")
# percentile check vs stored scores
sc = {r["id"]: r for r in (S if isinstance(S, list) else S.get("regions", []))}
print("\nstored score record sample keys:", list(next(iter(sc.values())).keys()) if sc else type(S))
# CAs with large relative government exclusion
print("\nCAs / all units: excluded gov works as share of D + gov")
for u, g in G.most_common():
    r = M.get(u)
    if not r: continue
    d = (r["metrics"].get("science_works_2021_2025") or {}).get("value") or 0
    print(f"  {r['name'][:34]:34s} type={r['cmatype']:2s} D={d:6d} gov_excl={g:6d} gov/(D+gov)={g/(d+g):.1%}")
