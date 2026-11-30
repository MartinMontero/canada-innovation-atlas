"""c06: N6 hand recomputation of science per 100k (mean 2021-2025 population) for 5 CMAs and 5 ERs,
reading the StatCan zips directly (independent of pipeline/builders/metrics.py). Also checks N3. No network."""
import csv, io, json, os, zipfile
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
def table(pid, dguids):
    z = zipfile.ZipFile(os.path.join(ROOT, "data/raw/statcan", f"{pid}-eng.zip"))
    n = [x for x in z.namelist() if "MetaData" not in x][0]
    out = {}
    with z.open(n) as fh:
        for r in csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8-sig")):
            if r["DGUID"] in dguids and r.get("Gender") == "Total - gender" and r.get("Age group") == "All ages":
                out.setdefault(r["DGUID"], {})[r["REF_DATE"]] = (float(r["VALUE"]), r["GEO"], r.get("STATUS"))
    return out
C = json.load(open(os.path.join(ROOT, "data/raw/openalex/cma_distinct_works_2021_2025.json"), encoding="utf-8"))
E = json.load(open(os.path.join(ROOT, "data/raw/openalex/er_distinct_works_2021_2025.json"), encoding="utf-8"))
MC = {r["id"]: r for r in json.load(open(os.path.join(ROOT, "data/processed/metrics/cma.json"), encoding="utf-8"))}
ME = {r["id"]: r for r in json.load(open(os.path.join(ROOT, "data/processed/metrics/er.json"), encoding="utf-8"))}
cma_ids = {"505": "2021S0503505", "535": "2021S0503535", "462": "2021S0503462", "725": "2021S0503725", "995": "2021S0504995"}
er_ids = {"2440": "2021S05002440", "3510": "2021S05003510", "4830": "2021S05004830", "6010": "2021S05006010", "4840": "2021S05004840"}
for label, pid, ids, src, key, M in (("CMA", "17100148", cma_ids, C["cmas"], "cmauid", MC), ("ER", "17100150", er_ids, E["ers"], "eruid", ME)):
    pops = table(pid, set(ids.values()))
    rows = {r[key]: r for r in src}
    print(f"== {label} ({pid}) ==")
    for uid, dg in ids.items():
        p = pops.get(dg, {})
        yrs = [str(y) for y in range(2021, 2026)]
        vals = [p[y][0] for y in yrs if y in p]
        mean = sum(vals) / len(vals) if len(vals) == 5 else None
        w = rows[uid]["distinct_works_2021_2025"]; t = rows[uid]["distinct_top10pct_works_2021_2025"]
        per = round(1e5 * w / mean, 2); share = round(100 * t / w, 2)
        m = M[uid]["metrics"]
        geo = p["2025"][1] if "2025" in p else "?"
        print(f"  {uid} {geo[:45]:45s} pops={[int(v) for v in vals]} mean={mean:.1f} works={w} top10={t}")
        print(f"      hand per100k={per} pipeline={m['science_works_per_100k']['value']} | hand top10%={share} pipeline={m['science_top10_share_pct']['value']} "
              f"| pipeline mean={m['population_mean_2021_2025']['value']} -> {'MATCH' if abs(per - m['science_works_per_100k']['value']) < 0.01 and abs(share - m['science_top10_share_pct']['value']) < 0.01 else 'MISMATCH'}")
        alt = round(1e5 * w / p["2025"][0], 2)
        print(f"      (for reference, 2025 population would give {alt}; difference {100*(alt/per-1):+.2f}%)")
# N3: units without a science row
have = {r["cmauid"] for r in C["cmas"]}
na = [r for u, r in MC.items() if u not in have]
bad = [r["name"] for r in na if r["metrics"]["science_works_per_100k"]["status"] != "na" or r["metrics"]["science_works_per_100k"]["value"] is not None
       or r["metrics"].get("science_works_2021_2025", {"status": "na"})["status"] != "na"]
print(f"\nN3: CMA/CA units without a science row: {len(na)}; with non-na science metrics: {bad}")
print("   types:", {t: sum(1 for r in na if r['cmatype'] == t) for t in ('B', 'CA')}, "examples:", [r["name"] for r in na][:8])
print("   any CMA/CA with a row but D == 0:", [(r["name"], r["distinct_works_2021_2025"]) for r in C["cmas"] if r["distinct_works_2021_2025"] == 0])
print("   any ER with a row but D == 0:", [(r["name"], r["distinct_works_2021_2025"], r["institutions"]) for r in E["ers"] if r["distinct_works_2021_2025"] == 0])
have_e = {r["eruid"] for r in E["ers"]}
print("   ERs without a row and their status:", [(r["name"], r["metrics"]["science_works_per_100k"]["status"]) for u, r in ME.items() if u not in have_e])
# web bundle check for N3
R = json.load(open(os.path.join(ROOT, "web/public/data/regions.json"), encoding="utf-8"))
print("   web regions.json type:", type(R).__name__)
