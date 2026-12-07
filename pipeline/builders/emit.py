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
           "findings.json", "provenance.json", "science_context.json"]  # insets load on demand
WONDERS = 25
BIOME_ORDER = ["boreal_forest", "temperate_forest", "prairie_cropland", "tundra", "wetland", "alpine_barren", "urban", "water"]

NEW_LAYER = "new in this build: checked by the pipeline tests; independent re-audit pending"
_SITES = json.load(open(os.path.join(os.path.dirname(__file__), "agreement_sites.json"), encoding="utf-8"))["agreements"]
# Re-audit S2 (§19): the caveat names the reviewed exceptions, read from the same list the builder uses.
PLACED_AT_OFFICE = ("each agreement is placed at the recipient's postal code, often a head office or a national "
                    "organisation that passes funds on (cluster organisations, CIFAR, Mitacs), except "
                    f"{len(_SITES)} reviewed agreements of $50M or more whose own description names their site "
                    f"({', '.join(s['place'] for s in _SITES)}), which are placed there; the inspector shows the "
                    "largest agreement's share and the pass-through share, and the value notes when one agreement is "
                    "over half the total")


def f10_closed():
    """F10 is closed when the population-weighted postal areas exist and place >= 99% of the population."""
    path = os.path.join(PROC, "fsa", "fsa_audit.json")
    if not os.path.exists(path):
        return False
    a = json.load(open(path, encoding="utf-8"))
    return a["placed"] >= 0.99 * a["da_population"]


# SPEC §5.8 display gating. A layer displays only when every condition is closed AND verified.
LAYERS = {
    "economy_gdp": {"display": True, "conditions": [],
                    "caveats": ["GDP 2022 for CMAs; CA values are imputed (≈)",
                                "13 CMAs carry a boundary-vintage flag (gdp_boundary_flag)"]},
    "business_density": {"display": True, "conditions": [],
                         "caveats": ["employer business locations, not firms (F11); CMA level only"]},
    # Cleared by the independent re-audit, qa/VERIFICATION_REPORT.md §13–§15 ("VERDICT: science layer may
    # display"). The disclosures it depends on must stay in place: science_context.json, the government-HQ
    # and coverage notes in both inspectors, How to read, and hollow points in the Region Explorer.
    "science": {"display": True, "conditions": [], "audit": "qa/VERIFICATION_REPORT.md §15",
                "caveats": ["Government bodies that are a jurisdiction root or are located in a capital's CMA/CA "
                            "are reported as government totals, not credited to a city or region",
                            "distinct works 2021-2025 per 100k mean population; top-10% share needs >= 500 works",
                            "in the largest regions only the 100 most active institutions are counted"]},
    # B1 (USPTO) is replaced by CIPO filings (pipeline/builders/patents.py); B2-B3 (REGPAT) became available on
    # 2026-12-07 and feed the intl_patents layer (pipeline/builders/regpat.py). B4 (CMA-level VC)
    # stays blocked, and the scale-up stage uses locations with 100+ employees instead. F5 passes
    # (docs/GRANTS.md). What is left is F10, the population-weighted postal areas: these layers switch on
    # when data/processed/fsa/fsa_weights.json exists and places at least 99% of the 2021 population.
    # Cleared by the independent re-audit, qa/VERIFICATION_REPORT.md §19 ("VERDICT: <layer> may display").
    "innovation_chain": {"display": False, "conditions": ["F10"], "audit": "qa/VERIFICATION_REPORT.md §19",
                         "reason": "the Patents stage needs population-weighted postal areas (F10)",
                         "caveats": ["Patents & IP from CIPO filings in Canada only",
                                     "startups: knowledge-intensive locations and business openings (CMAs only)",
                                     "scale-up: locations with 100+ employees, excluding education, health care and "
                                     "public administration (a size measure); CMA-level VC is blocked (B4)",
                                     "the 'Patents leaking abroad' diagnosis cannot be assessed with CIPO data",
                                     NEW_LAYER]},
    "federal_reach": {"display": False, "conditions": ["F10"], "audit": "qa/VERIFICATION_REPORT.md §20",
                      "reason": "recipients are placed by population-weighted postal areas (F10), not built yet",
                      "caveats": ["NRC-IRAP, Strategic Innovation Fund and Global Innovation Clusters commitments "
                                  "(agreements over $25k)",
                                  "BDC and the Canada Growth Fund are not in Proactive Disclosure", PLACED_AT_OFFICE,
                                  NEW_LAYER]},
    "patents_ip": {"display": False, "conditions": ["F10"], "audit": "qa/VERIFICATION_REPORT.md §19",
                   "reason": "inventors are placed by population-weighted postal areas (F10), not built yet",
                   "caveats": ["CIPO applications filed 2017-2021, annual mean per 100k, by inventor address (home or "
                               "workplace); filings abroad only are not counted",
                               "Canadian-owned share: current owners include a Canadian party (CIPO snapshot 2024-10-11)",
                               "the 'Patents leaking abroad' diagnosis cannot be assessed with CIPO data",
                               NEW_LAYER]},
    "intl_patents": {"display": False, "conditions": ["F10", "REGPAT"], "audit": "qa/VERIFICATION_REPORT.md §19",
                     "reason": "needs the OECD REGPAT archives and population-weighted census divisions (F10)",
                     "caveats": ["OECD REGPAT, August 2026: PCT international applications per 100k per year (annual "
                                 "mean of priority years 2019-2023; EPO 2018-2022 in the inspector), by inventor address",
                                 "fractional counts; inventors are placed by census division and spread over "
                                 "cities and regions by where the division's 2021 population lives, so places in the same "
                                 "division show about the same rate (a small town beside a big city shares its rate)",
                                 "inventors REGPAT could not place in a region are not counted", NEW_LAYER]},
    "tech_funding": {"display": False, "conditions": ["F10"], "audit": "qa/VERIFICATION_REPORT.md §20",
                     "reason": "recipients are placed by population-weighted postal areas (F10), not built yet",
                     "caveats": ["commitments (agreement values), not payments; latest amendment of each agreement; "
                                 "agreements over $25k",
                                 "tagged by AI, quantum and semiconductor words in programme, title and description",
                                 PLACED_AT_OFFICE, NEW_LAYER]},
    "stem_workforce": {"display": True, "conditions": [],
                       "caveats": ["2021 Census (25% sample), by where people live", NEW_LAYER]},
    "research_chairs": {"display": True, "conditions": [],
                        "caveats": ["Canada Research Chairs and Canada Excellence Research Chairs paid in 2024-25, "
                                    "by host institution", "INRS chairs are not placed (a multi-site network)",
                                    NEW_LAYER]},
    "venture_capital": {"display": True, "conditions": [], "scope": "province only (B4)",
                        "caveats": ["CVCA YTD Q3 2026 (nine months), provincial"]},
    "cluster_beacons": {"display": True, "conditions": [],
                        "caveats": ["head-office location from each cluster's own website; cluster members and "
                                    "projects are spread across Canada"]},
    "terrain": {"display": True, "conditions": []},
    "ai_compute": {"display": True, "conditions": [], "scope": "British Columbia only",
                   "caveats": ["AI compute and infrastructure organizations in British Columbia only, from the "
                               "BC AI Ecosystem Compass (bc-aicompass.ca, CC BY 4.0); other provinces have no "
                               "comparable verified list, so absence elsewhere means 'not covered', not 'none'"]},
    "ai_talent": {"display": False, "conditions": ["CIFAR-roster"],
                  "reason": "the Canada CIFAR AI Chairs roster has not been saved from cifar.ca and parsed yet"},
}


def f10_caveats():
    """State the CIPO audit's own located and transferred shares in the patents layer (audit M2, M3)."""
    path = os.path.join(PROC, "inputs", "patents_audit.json")
    if not os.path.exists(path):
        return
    a = load(path)
    caveats = LAYERS["patents_ip"]["caveats"]
    caveats.insert(1, f"{100 * a['located_share']:.1f}% of Canadian inventor shares are placed; the rest have no usable "
                      "postal code or a code that could not be placed (data/processed/inputs/patents_audit.json)")
    caveats[2] = ("Canadian-owned share: current owners include a Canadian party (CIPO snapshot 2024-10-11). It mostly "
                  f"reflects who filed: {100 * a['transferred_share_of_canadian_applicant']:.1f}% of applications with a "
                  "Canadian applicant passed to foreign owners after filing (shown separately in the inspector)")


def intl_patents_caveats():
    """State the REGPAT audit's own unplaced shares in the layer's caveat."""
    path = os.path.join(PROC, "inputs", "regpat_audit.json")
    if not os.path.exists(path):
        return
    a = load(path)
    share = lambda o: 100 * (1 - a[o]["placed_share"])
    caveats = LAYERS["intl_patents"]["caveats"]
    caveats[2] = (f"inventor shares REGPAT could not place in a Canadian region are not counted: "
                  f"{share('pct'):.1f}% of PCT and {share('epo'):.1f}% of EPO in the window")


def ai_talent_layer():
    """Open the AI talent layer when the roster is placed; its caveats state the audit's own counts."""
    path = os.path.join(PROC, "inputs", "ai_chairs_audit.json")
    a = load(path) if os.path.exists(path) else None
    if not a or not a["chairs_total"] or a["chairs_placed"] != a["chairs_total"]:
        return
    multi = sum(v for k, v in a["chairs_by_cma_count"].items() if int(k) > 1)
    layer = LAYERS["ai_talent"]
    layer.update({"display": True, "conditions": []})
    layer.pop("reason", None)
    layer["caveats"] = [
        f"Canada CIFAR AI Chairs as listed on cifar.ca ({a['roster_saved'][:10]}): {a['chairs_total']} chairs, each "
        "placed at every Canadian university or research institute named on its card",
        f"{multi} chairs are named at places in more than one metropolitan area and count in each, so the areas add "
        f"up to {a['cma_placements']}",
        "companies and universities outside Canada are not places",
        NEW_LAYER]
    no_city = [s["affiliation"] for s in a["skipped"] if s["reason"] == "no city-level location"]
    if no_city:
        layer["caveats"].insert(2, f"{', '.join(no_city)}: no city in the institution list, so not a place here; "
                                   "those chairs are placed by the other universities or institutes on their cards")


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


def beacons(national):
    """Global Innovation Cluster head offices (B6), geocoded through the repaired FSA polygons.

    Postal code -> FSA (first three characters) -> FSA representative point -> nearest land hex.
    No hand-entered coordinates: the postal codes are extracted from each cluster's saved page.
    """
    from shapely.geometry import shape

    hubs = load(os.path.join(RAW, "clusters", "hubs.extract.json"))["hubs"]
    fsa = {f["properties"]["CFSAUID"]: f for f in load(os.path.join(PROC, "boundaries", "fsa_2021.geojson"))["features"]}
    t = Transformer.from_crs("EPSG:4326", "ESRI:102001", always_xy=True)
    xs = np.array([h["x"] for h in national["hexes"]])
    ys = np.array([h["y"] for h in national["hexes"]])
    items = []
    for name, h in sorted(hubs.items()):
        if len(h["postal_codes"]) != 1:
            continue
        code = h["postal_codes"][0]
        f = fsa.get(code[:3])
        if not f:
            continue
        pt = shape(f["geometry"]).representative_point()
        x, y = t.transform(pt.x, pt.y)
        k = int(np.argmin((xs - x) ** 2 + (ys - y) ** 2))
        hx = national["hexes"][k]
        items.append({"name": name, "postal_code": code, "fsa": code[:3], "fsa_pruid": f["properties"]["PRUID"],
                      "q": hx["q"], "r": hx["r"], "cma": hx["cma"], "pr": hx["pr"], "source_url": h["source_url"]})
    return {"status": "ok", "source": "each cluster's website (data/raw/clusters/)",
            "method": "postal code -> FSA representative point -> nearest land hex", "items": items}


def ai_compute(national):
    """BC AI compute & infrastructure organizations (BC AI Ecosystem Compass, CC BY 4.0)."""
    d = load(os.path.join(RAW, "bcaicompass", "ecosystem.json"))
    t = Transformer.from_crs("EPSG:4326", "ESRI:102001", always_xy=True)
    xs = np.array([h["x"] for h in national["hexes"]])
    ys = np.array([h["y"] for h in national["hexes"]])
    items = []
    for o in d["organizations"]:
        if o.get("category") != "Compute & Infrastructure" or o.get("lat") is None:
            continue
        x, y = t.transform(o["lng"], o["lat"])
        k = int(np.argmin((xs - x) ** 2 + (ys - y) ** 2))
        hx = national["hexes"][k]
        items.append({"id": o["id"], "name": o["name"], "location": o.get("location"), "org_type": o.get("orgType"),
                      "geo_precision": o.get("geoPrecision"), "source_url": o.get("sourceUrl"),
                      "source_date": o.get("sourceDate"), "q": hx["q"], "r": hx["r"], "cma": hx["cma"], "er": hx["er"],
                      "pr": hx["pr"]})
    return {"status": "ok", "scope": "British Columbia only", "source": d.get("url") or "https://bc-aicompass.ca/",
            "license": d.get("license"), "generated": d.get("generated"),
            "credit": "BC AI Ecosystem Compass (bc-aicompass.ca), CC BY 4.0", "items": items}


def science_context():
    """Disclosures the science layer depends on (re-audit M1, m2): what was excluded and why."""
    d = load(os.path.join(RAW, "openalex", "cma_distinct_works_2021_2025.json"))
    gov, umb, unloc = d["government_excluded"], d["umbrellas_excluded"], d.get("unlocated_excluded", {})
    per_cma = {}
    for v in gov.values():
        c = v.get("geocoded_cmauid")
        if c:
            e = per_cma.setdefault(c, {"government_records": 0, "government_own_works": 0})
            e["government_records"] += 1
            e["government_own_works"] += v["own_works_2021_2025"]
    for r in d["cmas"]:
        e = per_cma.setdefault(r["cmauid"], {"government_records": 0, "government_own_works": 0})
        e["coverage_pct"] = r["coverage_pct"]
        e["institutions"] = r["institutions"]
        e["institutions_queried"] = r["institutions_queried"]
    # Same disclosures per economic region (re-check M1-ER): government bodies are placed in ERs
    # with the same point-in-polygon rule as the ER science source.
    from pipeline.sources.openalex_cma import assign_ers

    inst = load(os.path.join(RAW, "openalex", "institutions_ca.json"))
    er_of, _ = assign_ers(inst)
    er_file = load(os.path.join(RAW, "openalex", "er_distinct_works_2021_2025.json"))
    per_er = {}
    for iid, v in gov.items():
        e_id = er_of.get(iid)
        if e_id:
            e = per_er.setdefault(e_id, {"government_records": 0, "government_own_works": 0})
            e["government_records"] += 1
            e["government_own_works"] += v["own_works_2021_2025"]
    for r in er_file["ers"]:
        e = per_er.setdefault(r["eruid"], {"government_records": 0, "government_own_works": 0})
        e["coverage_pct"] = r["coverage_pct"]
        e["institutions"] = r["institutions"]
        e["institutions_queried"] = r["institutions_queried"]
    top = lambda m, n: sorted(({"name": v["display_name"], "own_works_2021_2025": v["own_works_2021_2025"],
                                "cmauid": v.get("geocoded_cmauid")} for v in m.values()),
                              key=lambda x: -x["own_works_2021_2025"])[:n]
    return {
        "rule_government": "Government bodies that are a jurisdiction root or are located in a capital's CMA/CA "
                           "are reported as government totals, not credited to a city.",
        "government": {"records": len(gov), "own_works_2021_2025": sum(v["own_works_2021_2025"] for v in gov.values()),
                       "top": top(gov, 15)},
        "umbrellas": {"records": len(umb), "own_works_2021_2025": sum(v["own_works_2021_2025"] for v in umb.values()),
                      "top": top(umb, 15)},
        "unlocated": {"records": len(unloc), "own_works_2021_2025": sum(v["own_works_2021_2025"] for v in unloc.values()),
                      "top": top(unloc, 15)},
        "top_n_cap": 100,
        "by_cma": per_cma,
        "by_er": per_er,
        "note_own_works": "Excluded totals count each body's own works; they overlap with city counts through co-authorship.",
    }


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
    "data/raw/clusters/hubs.extract.json", "data/raw/boundaries/fsa_2021.geojson",
    "data/raw/bcaicompass/ecosystem.json",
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
    dump("map_features.json", {"cities": cities, "wonders": wonders(national), "beacons": beacons(national),
                               "ai_compute": ai_compute(national)})
    dump("science_context.json", science_context())
    ai_talent_layer()
    intl_patents_caveats()
    f10_caveats()
    closed = {"F10"} if f10_closed() else set()
    if os.path.exists(os.path.join(PROC, "inputs", "regpat.json")):
        closed.add("REGPAT")
    for layer in LAYERS.values():
        if layer["conditions"] and set(layer["conditions"]) <= closed:
            # SPEC §5.8 "closed AND verified" (audit M9, qa/VERIFICATION_REPORT.md §17): closed data conditions are not
            # enough; the layer also needs an "audit" key naming an independent verdict that it may display.
            if layer.get("audit"):
                layer["display"] = True
                layer.pop("reason", None)
                if NEW_LAYER in layer.get("caveats", []):
                    layer["caveats"].remove(NEW_LAYER)
            else:
                layer["display"] = False
                layer["reason"] = "data conditions are met; waiting for an independent audit verdict (SPEC §5.8)"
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
