"""Round 2: mutation testing of pipeline/verify on a TEMP COPY (argv[1]) of the repo subset (never the real data).
Each mutation is applied, the relevant tests run, then the file is restored. A mutation that still PASSES is a test gap.
Usage: python b05_mutation_tests.py <temp_copy_root> <python_exe>"""
import csv
import io
import json
import os
import shutil
import subprocess
import sys
import zipfile

T, PY = sys.argv[1], sys.argv[2]


def run(k):
    r = subprocess.run([PY, "-m", "pytest", "pipeline/verify", "-q", "-p", "no:cacheprovider", "-k", k],
                       cwd=T, capture_output=True, text=True)
    last = [l for l in r.stdout.splitlines() if l.strip()][-1]
    return r.returncode == 0, last


def backup(rel):
    p = os.path.join(T, rel)
    shutil.copy2(p, p + ".bak")
    return p


def restore(rel):
    p = os.path.join(T, rel)
    shutil.move(p + ".bak", p)


def mutate_gdp(drop=None, scale=None):
    rel = "data/raw/statcan/36100468-eng.zip"
    p = backup(rel)
    z = zipfile.ZipFile(p + ".bak")
    rows = list(csv.reader(io.TextIOWrapper(z.open("36100468.csv"), encoding="utf-8-sig")))
    meta = z.read("36100468_MetaData.csv")
    out = [rows[0]]
    for r in rows[1:]:
        if drop and r[0] == "2022" and r[1].startswith(drop):
            continue
        if scale and r[0] == "2022" and r[1].startswith(scale[0]):
            r = r[:]; r[9] = str(round(float(r[9]) * scale[1]))
        out.append(r)
    buf = io.StringIO(); csv.writer(buf, lineterminator="\n").writerows(out)
    with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as w:
        w.writestr("36100468.csv", "﻿" + buf.getvalue())
        w.writestr("36100468_MetaData.csv", meta)
    return rel


results = []
def case(name, apply, k, expect_fail=True):
    rel = apply()
    ok, last = run(k)
    restore(rel) if isinstance(rel, str) else [restore(x) for x in rel]
    gap = ok if expect_fail else (not ok)
    results.append((name, "PASSED (test gap)" if ok else "FAILED (caught)", last))
    print(f"{'GAP ' if gap else 'ok  '} {name}: {'passes' if ok else 'fails'} | {last}", flush=True)


K_GDP = "gdp"
case("GDP: drop Belleville 2022", lambda: mutate_gdp(drop="Belleville"), K_GDP)
case("GDP: drop Drummondville 2022", lambda: mutate_gdp(drop="Drummondville"), K_GDP)
case("GDP: drop Ottawa-Gatineau QC part 2022", lambda: mutate_gdp(drop="Ottawa – Gatineau, Quebec part"), K_GDP)
case("GDP: Toronto x1.0005 (+$261M)", lambda: mutate_gdp(scale=("Toronto", 1.0005)), K_GDP)
case("GDP: Toronto x1000 (unit error)", lambda: mutate_gdp(scale=("Toronto", 1000)), K_GDP)


def mutate_cvca_swap():
    rel = "data/raw/cvca/venture-capital-2026-q3.html"
    p = backup(rel)
    t = open(p, encoding="utf-8").read()
    t = t.replace("489.8", "499.8", 1).replace("635.7", "625.7", 1)  # Alberta +10, BC -10: total/top4/Ontario unchanged
    open(p, "w", encoding="utf-8").write(t)
    # keep the worker's parsed copy consistent (sum unchanged anyway)
    return rel
case("CVCA: Alberta +$10M / BC -$10M in raw HTML", mutate_cvca_swap, "cvca")


def mutate_cvca_deals():
    rel = "data/raw/cvca/venture-capital-2026-q3.html"
    p = backup(rel)
    t = open(p, encoding="utf-8").read()
    i = t.find("Saskatchewan"); j = t.find(">5<", i)
    open(p, "w", encoding="utf-8").write(t)
    return rel


def mutate_oa(fn):
    rel = "data/raw/openalex/cma_distinct_works_2021_2025.json"
    p = backup(rel)
    d = json.load(open(p, encoding="utf-8"))
    fn(d)
    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    return rel


def sag_inflate(d):
    r = [x for x in d["cmas"] if x["cmauid"] == "408"][0]
    r["distinct_works_2021_2025"] = 49596
    r["distinct_top10pct_works_2021_2025"] = 8869
case("OpenAlex: Saguenay distinct works back to inflated 49,596", lambda: mutate_oa(sag_inflate), "distinct")


def gdq_back(d):
    k = [k for k, v in d["umbrellas_excluded"].items() if v["display_name"] == "Gouvernement du Québec"][0]
    del d["umbrellas_excluded"][k]
    r = [x for x in d["cmas"] if x["cmauid"] == "408"][0]
    r["queried_ids"].append(k)
case("OpenAlex: Gouvernement du Québec re-included in Saguenay", lambda: mutate_oa(gdq_back), "distinct")


def tor_x10(d):
    r = [x for x in d["cmas"] if x["cmauid"] == "535"][0]
    r["distinct_works_2021_2025"] = 10 * r["distinct_works_2021_2025"] // 10 + 100000  # +100k works
case("OpenAlex: Toronto +100,000 works", lambda: mutate_oa(tor_x10), "distinct")


def drop_cma(d):
    d["cmas"] = [x for x in d["cmas"] if x["cmauid"] != "933"]
case("OpenAlex: Vancouver row deleted", lambda: mutate_oa(drop_cma), "distinct")


def mutate_manifest():
    rel = "data/manifest.json"
    p = backup(rel)
    m = json.load(open(p, encoding="utf-8"))
    for d in m["datasets"]:
        d["sha256"] = None
    json.dump(m, open(p, "w", encoding="utf-8"))
    return rel
case("Manifest: every sha256 set to null", mutate_manifest, "manifest")


def mutate_processed_fsa():
    rel = "data/processed/boundaries/cma_ca_2021.geojson"
    p = backup(rel)
    d = json.load(open(p, encoding="utf-8"))
    for f in d["features"]:
        if f["properties"]["CMAUID"] == "725":  # shift Saskatoon polygon 0.5 deg east
            def sh(c):
                return [sh(x) for x in c] if isinstance(c[0], list) else [c[0] + 2.0, c[1]]
            f["geometry"]["coordinates"] = sh(f["geometry"]["coordinates"])
    json.dump(d, open(p, "w", encoding="utf-8"))
    return rel
case("Processed CMA layer: Saskatoon polygon shifted 2.0 deg east", mutate_processed_fsa, "canary or processed")

json.dump(results, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "b05_mutation_tests.out.json"), "w"), indent=1)
