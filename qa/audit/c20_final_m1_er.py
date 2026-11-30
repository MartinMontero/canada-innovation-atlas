"""c20: final check of M1-ER and m5/m6 (section 15). No network."""
import json, os, sys, collections, re
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
from pipeline.sources import openalex_cma as oc
from pipeline.sources.science_grants import works_2021_2025 as w
J = lambda p: json.load(open(os.path.join(ROOT, p), encoding="utf-8"))
inst = J("data/raw/openalex/institutions_ca.json"); by_id = {oc.short(i): i for i in inst}
er, ern = oc.assign_ers(inst)
E = J("data/raw/openalex/er_distinct_works_2021_2025.json")
ctx = J("web/public/data/science_context.json")
G, N = collections.Counter(), collections.Counter()
for k in E["government_excluded"]:
    if er[k]: G[er[k]] += w(by_id[k]); N[er[k]] += 1
rows = {r["eruid"]: r for r in E["ers"]}
bad = []
for u in set(G) | set(rows):
    c = ctx["by_er"].get(u)
    if c is None: bad.append((u, "missing")); continue
    if c["government_records"] != N[u] or c["government_own_works"] != G[u]: bad.append((u, "gov", c, N[u], G[u]))
    if u in rows and (c.get("coverage_pct") != rows[u]["coverage_pct"] or c.get("institutions") != rows[u]["institutions"]
                      or c.get("institutions_queried") != rows[u]["institutions_queried"]): bad.append((u, "coverage"))
print("by_er entries:", len(ctx["by_er"]), "independent mismatches:", bad)
print("gov works placed in some ER + outside ERs = total:", sum(G.values()), "+",
      sum(w(by_id[k]) for k in E["government_excluded"] if not er[k]), "=", ctx["government"]["own_works_2021_2025"])
for u in ("3510", "2420", "6110", "6010", "1250", "3530", "2440"):
    print(f"  {u} {ern[u]['name'][:28]:28s}", ctx["by_er"].get(u))
Mer = {r["id"]: r for r in J("data/processed/metrics/er.json")}
sci = [u for u, r in Mer.items() if r["metrics"]["science_works_per_100k"]["status"] == "ok"]
print("ERs with science data lacking a context row:", [u for u in sci if u not in ctx["by_er"]])
# ER units where coverage<100 (note shown)
print("ERs with coverage note:", sorted((ern[u]["name"][:20], v["coverage_pct"]) for u, v in ctx["by_er"].items() if v.get("coverage_pct") is not None and v["coverage_pct"] < 100))
print("\n== m5 ==")
from pipeline.builders.metrics import MIN_WORKS_FOR_SHARE
print("MIN_WORKS_FOR_SHARE", MIN_WORKS_FOR_SHARE)
for lvl in ("cma", "er"):
    M = J(f"data/processed/metrics/{lvl}.json"); S = J(f"data/processed/scores/{lvl}.json"); sc = {r["id"]: r for r in S["regions"]}
    viol = [r["name"] for r in M if "science_works_2021_2025" in r["metrics"] and
            ((r["metrics"]["science_works_2021_2025"]["value"] < MIN_WORKS_FOR_SHARE) != (r["metrics"]["science_top10_share_pct"]["status"] == "na"))]
    strong_small = [(r["name"], r["metrics"]["science_works_2021_2025"]["value"], sc[r["id"]]["stages"]["science"]["score"]) for r in M
                    if r["id"] in sc and "science_works_2021_2025" in r["metrics"] and sc[r["id"]]["stages"]["science"]["strong"]
                    and r["metrics"]["science_works_2021_2025"]["value"] < 1500]
    print(f"{lvl}: threshold violations {viol}; share ranked over {S['indicators_ranked'].get('science_top10_share_pct')}; strong with <1500 works: {strong_small}")
# bundle regions.json consistent with processed metrics
R = J("web/public/data/regions.json")
er_b = {r["id"]: r for r in R["er"]}; cma_b = {r["id"]: r for r in R["cma"]}
diff = [u for u, r in Mer.items() if er_b[u]["metrics"]["science_top10_share_pct"] != r["metrics"]["science_top10_share_pct"]]
print("bundle ER share differs from processed:", diff)
print("\n== layer gating ==", J("web/public/data/layers.json")["science"])
src = open(os.path.join(ROOT, "web/src/components/Explorer.tsx"), encoding="utf-8").read()
print("Explorer uses by_cma for hollow points:", "by_cma" in src, "| scienceAxis note:", "scienceHqFlag" in src)
i18n = open(os.path.join(ROOT, "web/src/i18n.ts"), encoding="utf-8").read()
print("govHq text:", re.search(r"govHq: \{\s*en: \"([^\"]+)\"", i18n).group(1))
print("scienceHqFlag text:", re.search(r"scienceHqFlag: \{\s*en: \"([^\"]+)\"", i18n).group(1))
