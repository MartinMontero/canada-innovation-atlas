"""c13: ER rank sensitivity to government exclusions (bound D + own excluded works; estimate D + 0.5 x own). No network."""
import json, os, sys, collections
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
from pipeline.sources import openalex_cma as oc
from pipeline.sources.science_grants import works_2021_2025 as w
inst = json.load(open(os.path.join(ROOT, "data/raw/openalex/institutions_ca.json"), encoding="utf-8"))
by_id = {oc.short(i): i for i in inst}
er, ern = oc.assign_ers(inst)
E = json.load(open(os.path.join(ROOT, "data/raw/openalex/er_distinct_works_2021_2025.json"), encoding="utf-8"))
G = collections.Counter()
for k in E["government_excluded"]:
    if er[k]: G[er[k]] += w(by_id[k])
M = {r["id"]: r for r in json.load(open(os.path.join(ROOT, "data/processed/metrics/er.json"), encoding="utf-8"))}
ok = {u: r for u, r in M.items() if r["metrics"]["science_works_per_100k"]["status"] == "ok"}
D = {u: r["metrics"]["science_works_2021_2025"]["value"] for u, r in ok.items()}
P = {u: r["metrics"]["population_mean_2021_2025"]["value"] for u, r in ok.items()}
def rk(f):
    v = {u: 1e5 * f(u) / P[u] for u in ok}; o = sorted(v, key=lambda u: -v[u]); return {u: i + 1 for i, u in enumerate(o)}, v
b, vb = rk(lambda u: D[u]); e, ve = rk(lambda u: D[u] + 0.5 * G[u]); hi, vh = rk(lambda u: D[u] + G[u])
for u, g in G.most_common(12):
    if u in ok:
        print(f"{ok[u]['name'][:30]:30s} D={D[u]:6d} gov_excl={g:6d} rank {b[u]:2d} -> est {e[u]:2d} (0.5x) -> bound {hi[u]:2d}")
