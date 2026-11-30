"""Phase 3: emit the static web bundle (web/public/data/) and validate it.

Inputs: data/processed/{hex,metrics,scores}/ and data/raw/openalex (Wonders).
Outputs (compact JSON, no NaN/Infinity):
  hex20.json            national 20 km grid: columns q, r, biome, pr, er, cd, cma
  hex10_<corridor>.json corridor insets (same columns)
  regions.json          CMA/CA, ER and PR records with metric records
  scores.json           Track 1 / Track 2 results for CMAs and ERs
  map_features.json     city hexes + 4X yields, University Wonders, Cluster Beacons
  layers.json           which lenses may display, and why not (SPEC §5.8)
  provenance.json       every input file with its manifest sha256, and build info

Usage:  .venv\\Scripts\\python -m pipeline.builders.emit
"""
import json
import math
import os
import sys
from datetime import datetime, timezone

import numpy as np
from pyproj import Transformer

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PROC = os.path.join(ROOT, "data", "processed")
RAW = os.path.join(ROOT, "data", "raw")
WEB = os.path.join(ROOT, "web", "public", "data")
MAX_INITIAL_BYTES = 15 * 1024 * 1024
INITIAL = ["hex20.json", "regions.json", "scores.json", "map_features.json", "layers.json",
           "findings.json", "provenance.json"]  # insets load on demand
WONDERS = 25
BIOME_ORDER = ["boreal_forest", "temperate_forest", "prairie_cropland", "tundra", "wetland", "alpine_barren", "urban", "water"]

# SPEC §5.8 display gating. A layer displays only when every condition is closed AND verified.
LAYERS = {
    "economy_gdp": {"display": True, "conditions": [],
                    "caveats": ["GDP 2022 for CMAs; CA values are imputed (≈)",
                                "13 CMAs carry a boundary-vintage flag (gdp_boundary_flag)"]},
    "business_density": {"display": True, "conditions": [],
                         "caveats": ["employer business locations, not firms (F11); CMA level only"]},
    "science": {"display": False, "conditions": ["N1", "N2", "N3", "N6"],
                "reason": "N1 (uniform government rule) and N2 (ER science) are implemented but not yet re-audited",
                "caveats": ["federal/provincial government bodies in capitals are reported as national totals"]},
    "innovation_chain": {"display": False, "conditions": ["B1", "B2", "B4"],
                         "reason": "Patents and Scaleup stages are blocked, so no Track 1 outcome is computable"},
    "federal_reach": {"display": False, "conditions": ["F5", "F10"],
                      "reason": "grant crosswalk and population-weighted FSA mapping not built"},
    "patents_ip": {"display": False, "conditions": ["B1", "B2", "B3"], "reason": "patent data blocked"},
    "venture_capital": {"display": True, "conditions": [], "scope": "province only (B4)",
                        "caveats": ["CVCA YTD Q3 2026 (nine months), provincial"]},
    "cluster_beacons": {"display": False, "conditions": ["B6"],
                        "reason": "no primary source for cluster hub locations (ISED pages name none)"},
    "terrain": {"display": True, "conditions": []},
}


def load(path):
    return json.load(open(path, encoding="utf-8"))


def reject_constant(name):
    raise ValueError(f"non-finite JSON constant {name}")


def dump(name, obj):
    os.makedirs(WEB, exist_ok=True)
    path = os.path.join(WEB, name)
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


def columns(hexes):
    biome_idx = {b: i for i, b in enumerate(BIOME_ORDER)}
    return {
        "q": [h["q"] for h in hexes], "r": [h["r"] for h in hexes],
        "biome": [biome_idx.get(h["biome"], -1) for h in hexes],
        "pr": [h["pr"] for h in hexes], "er": [h["er"] for h in hexes],
        "cd": [h["cd"] for h in hexes], "cma": [h["cma"] for h in hexes],
    }


def grid_bundle(src):
    d = load(os.path.join(PROC, "hex", src))
    meta = dict(d["meta"])
    meta.pop("biomes", None)
    meta["biome_order"] = BIOME_ORDER
    meta["biome_missing"] = -1
    return {"meta": meta, "columns": columns(d["hexes"])}, d


def yields(metrics):
    def take(key, label):
        v = metrics.get(key) or {"value": None, "status": "na"}
        return {"metric": key, "label": label, "value": v["value"], "status": v["status"],
                "is_estimated": v.get("is_estimated", False), "year": v.get("year")}
    return {"gold": take("gdp_musd", "GDP ($M)"),
            "science": take("science_works_2021_2025", "Distinct research works 2021-25"),
            "industry": take("business_locations_per_1k", "Employer business locations per 1,000"),
            "growth": take("vc_per_capita", "VC per capita")}


def wonders(national):
    from pipeline.sources.science_grants import works_2021_2025  # noqa: F401  (same window helper)

    inst = load(os.path.join(RAW, "openalex", "institutions_ca.json"))
    excluded = load(os.path.join(RAW, "openalex", "cma_distinct_works_2021_2025.json"))
    skip = set(excluded["umbrellas_excluded"]) | set(excluded["government_excluded"])

    def cites(i):
        return sum(c.get("cited_by_count", 0) for c in i.get("counts_by_year", []) if 2021 <= c["year"] <= 2025)

    unis = [i for i in inst if i.get("type") == "education" and i["id"].rsplit("/", 1)[-1] not in skip]
    unis.sort(key=lambda i: -cites(i))
    t = Transformer.from_crs("EPSG:4326", "ESRI:102001", always_xy=True)
    xs = np.array([h["x"] for h in national["hexes"]])
    ys = np.array([h["y"] for h in national["hexes"]])
    out = []
    for rank, i in enumerate(unis[:WONDERS], 1):
        g = i["geo"]
        x, y = t.transform(g["longitude"], g["latitude"])
        k = int(np.argmin((xs - x) ** 2 + (ys - y) ** 2))
        out.append({"rank": rank, "openalex_id": i["id"].rsplit("/", 1)[-1], "name": i["display_name"],
                    "city": g.get("city"), "citations_received_2021_2025": cites(i),
                    "q": national["hexes"][k]["q"], "r": national["hexes"][k]["r"],
                    "dist_km": round(math.hypot(xs[k] - x, ys[k] - y) / 1000, 2)})
    return {"source": "OpenAlex counts_by_year.cited_by_count, 2021-2025 (citations received)",
            "rule": f"top {WONDERS} education institutions; umbrella and government records excluded",
            "items": out}


def provenance(inputs):
    man = {d["local_path"]: d for d in load(os.path.join(ROOT, "data", "manifest.json"))["datasets"]}
    rows = []
    for p in inputs:
        d = man.get(p)
        rows.append({"path": p, "source": d and d.get("source"), "source_url": d and d.get("source_url"),
                     "table_id": d and d.get("table_id"), "data_year": d and d.get("data_year"),
                     "sha256": d and d.get("sha256"), "fetched_at": d and d.get("fetched_at"),
                     "in_manifest": d is not None})
    return rows


RAW_INPUTS = [
    "data/raw/statcan/17100148-eng.zip", "data/raw/statcan/17100135-eng.zip", "data/raw/statcan/17100150-eng.zip",
    "data/raw/statcan/17100005-eng.zip", "data/raw/statcan/36100468-eng.zip", "data/raw/statcan/36100222-eng.zip",
    "data/raw/statcan/27100359-eng.zip", "data/raw/statcan/33101176-eng.zip",
    "data/raw/openalex/institutions_ca.json", "data/raw/openalex/cma_distinct_works_2021_2025.json",
    "data/raw/openalex/er_distinct_works_2021_2025.json", "data/raw/cvca/venture-capital-2026-q3.parsed.json",
    "data/raw/boundaries/pr_2021.geojson", "data/raw/boundaries/er_2021.geojson",
    "data/raw/boundaries/cd_2021.geojson", "data/raw/boundaries/cma_ca_2021.geojson",
    "data/raw/nrcan/landcover-2020-overview.tif", "data/raw/nrcan/ClassIndex_v2.pdf",
]


def main() -> int:
    nat_bundle, national = grid_bundle("hex20_national.json")
    dump("hex20.json", nat_bundle)
    insets = []
    for f in sorted(os.listdir(os.path.join(PROC, "hex"))):
        if f.startswith("hex10_"):
            b, _ = grid_bundle(f)
            dump(f.replace("hex10_", "hex10_"), b)
            insets.append(f)

    cma = load(os.path.join(PROC, "metrics", "cma.json"))
    er = load(os.path.join(PROC, "metrics", "er.json"))
    pr = load(os.path.join(PROC, "metrics", "pr.json"))
    # All 293 CDs from the boundary layer (small CDs may only appear in 10 km insets).
    cd_feats = load(os.path.join(PROC, "boundaries", "cd_2021.geojson"))["features"]
    cds = sorted({f["properties"]["CDUID"] for f in cd_feats})
    dump("regions.json", {"cma": cma, "er": er, "pr": pr, "cd_ids": cds})

    scores = {lvl: load(os.path.join(PROC, "scores", f"{lvl}.json")) for lvl in ("cma", "er")}
    dump("scores.json", scores)

    cities = []
    for c in cma:
        ch = national["cities"].get(c["id"])
        if ch:
            cities.append({"id": c["id"], "name": c["name"], "cmatype": c["cmatype"], "q": ch["q"], "r": ch["r"],
                           "yields": yields(c["metrics"])})
    dump("map_features.json", {"cities": cities, "wonders": wonders(national),
                               "beacons": {"status": "blocked", "reason": LAYERS["cluster_beacons"]["reason"], "items": []}})
    dump("layers.json", LAYERS)

    from pipeline.builders import findings as findings_builder
    cards = findings_builder.build()
    hidden = [c["id"] for c in cards if not LAYERS[c["layer"]]["display"]]
    if hidden:
        raise RuntimeError(f"findings use hidden layers: {hidden}")
    dump("findings.json", cards)

    dump("provenance.json", {
        "built_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "phase": int(open(os.path.join(ROOT, "docs", "PHASE.txt")).read().strip()),
        "builders": ["pipeline.sources.normalize_boundaries", "pipeline.builders.hexgrid",
                     "pipeline.builders.metrics", "pipeline.builders.score_pipeline",
                     "pipeline.builders.findings", "pipeline.builders.emit"],
        "inputs": provenance(RAW_INPUTS),
        "insets": insets,
    })
    report = validate()
    print(json.dumps(report, indent=1))
    return 0 if report["ok"] else 1


# ------------------------------------------------------------------ validator

def validate():
    problems = []
    sizes = {f: os.path.getsize(os.path.join(WEB, f)) for f in os.listdir(WEB) if f.endswith(".json")}
    initial = sum(sizes[f] for f in INITIAL)
    if initial > MAX_INITIAL_BYTES:
        problems.append(f"initial payload {initial} bytes > {MAX_INITIAL_BYTES}")
    data = {}
    for f in sizes:
        try:
            data[f] = json.load(open(os.path.join(WEB, f), encoding="utf-8"), parse_constant=reject_constant)
        except Exception as exc:
            problems.append(f"{f}: {exc}")

    regions = data["regions.json"]
    ids = {"pr": {r["id"] for r in regions["pr"]}, "er": {r["id"] for r in regions["er"]},
           "cma": {r["id"] for r in regions["cma"]}, "cd": set(regions["cd_ids"])}
    for f in [f for f in sizes if f.startswith("hex")]:
        cols = data[f]["columns"]
        n = len(cols["q"])
        if any(len(v) != n for v in cols.values()):
            problems.append(f"{f}: ragged columns")
        for key in ("pr", "er", "cd"):
            bad = sum(1 for v in cols[key] if v not in ids[key])
            if bad:
                problems.append(f"{f}: {bad} hexes with unknown/missing {key}")
        bad = sum(1 for v in cols["cma"] if v is not None and v not in ids["cma"])
        if bad:
            problems.append(f"{f}: {bad} hexes with unknown cma")
        if len(set(zip(cols["q"], cols["r"]))) != n:
            problems.append(f"{f}: duplicate hex coordinates")

    hexset = set(zip(data["hex20.json"]["columns"]["q"], data["hex20.json"]["columns"]["r"]))
    feats = data["map_features.json"]
    for c in feats["cities"]:
        if (c["q"], c["r"]) not in hexset:
            problems.append(f"city {c['id']} not on a land hex")
    if len(feats["cities"]) != len(regions["cma"]):
        problems.append(f"{len(feats['cities'])} city hexes for {len(regions['cma'])} CMA/CAs")
    for w in feats["wonders"]["items"]:
        if (w["q"], w["r"]) not in hexset:
            problems.append(f"wonder {w['name']} not on a land hex")

    for level in ("cma", "er", "pr"):
        for r in regions[level]:
            for k, v in r["metrics"].items():
                st = v["status"]
                if st not in ("ok", "estimated", "na", "blocked"):
                    problems.append(f"{level} {r['id']} {k}: bad status {st}")
                if st in ("ok", "estimated") and v["value"] is None:
                    problems.append(f"{level} {r['id']} {k}: {st} without value")
                if st in ("na", "blocked") and v["value"] is not None:
                    problems.append(f"{level} {r['id']} {k}: {st} with a value")
                if st == "estimated" and not v["is_estimated"]:
                    problems.append(f"{level} {r['id']} {k}: estimated but is_estimated false")
                if st == "ok" and v.get("is_estimated"):
                    problems.append(f"{level} {r['id']} {k}: ok but is_estimated true")

    prov = data["provenance.json"]["inputs"]
    problems += [f"input not in manifest: {p['path']}" for p in prov if not p["in_manifest"]]
    return {"ok": not problems, "problems": problems[:50], "initial_payload_bytes": initial,
            "files": sizes}


if __name__ == "__main__":
    sys.exit(main())
