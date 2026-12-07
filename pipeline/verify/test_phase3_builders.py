"""Phase 3: hex grid, metrics, scoring engine and web bundle.

Grid/metrics/bundle tests read data/processed/ and web/public/data/ (rebuild with
the commands in CLAUDE.md). Scoring-rule tests use synthetic fixtures only; they
test the rules, not data, so they never feed a displayed number.
"""
import csv
import io
import json
import math
import os
import random
import zipfile

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PROC = os.path.join(ROOT, "data", "processed")
WEB = os.path.join(ROOT, "web", "public", "data")
GOLDEN = json.load(open(os.path.join(os.path.dirname(__file__), "golden_benchmarks.json"), encoding="utf-8"))


def need(path):
    if not os.path.exists(path):
        pytest.fail(f"missing build output: {path} (run the Phase 3 builders)")
    return path


@pytest.fixture(scope="module")
def national():
    return json.load(open(need(os.path.join(PROC, "hex", "hex20_national.json")), encoding="utf-8"))


# ---------------------------------------------------------------- grid

def test_hex_geometry_is_equal_area_by_independent_geodesic_check(national):
    """Recompute ellipsoidal area of random hexes with our own vertex math (not the builder's)."""
    from pyproj import Geod, Transformer

    d = national["meta"]["spacing_m"]
    s = d / math.sqrt(3)
    inv = Transformer.from_crs("ESRI:102001", "EPSG:4326", always_xy=True)
    geod = Geod(ellps="GRS80")
    target = math.sqrt(3) / 2 * d * d
    random.seed(11)
    devs = []
    for h in random.sample(national["hexes"], 300):
        vx = [h["x"] + s * math.sin(math.radians(60 * k)) for k in range(6)]
        vy = [h["y"] + s * math.cos(math.radians(60 * k)) for k in range(6)]
        lon, lat = inv.transform(vx, vy)
        a, _ = geod.polygon_area_perimeter(lon, lat)
        devs.append(abs(abs(a) - target) / target * 100)
    assert max(devs) < GOLDEN["national_bounds"]["hex_grid"]["area_variance_max_pct"]
    assert national["meta"]["area_check"]["max_rel_dev_pct"] < 0.5
    assert abs(national["meta"]["hex_area_km2"] - 346.4102) < 1e-3


def test_hex_count_matches_province_polygon_area(national):
    """Grid sampling: hex count x hex area must equal the area of the land polygons (within 1%)."""
    from pipeline.builders.hexgrid import load_layer

    _, geoms, _ = load_layer("pr_2021", "PRUID")
    poly_km2 = sum(g.area for g in geoms) / 1e6
    grid_km2 = national["meta"]["count"] * national["meta"]["hex_area_km2"]
    assert abs(grid_km2 - poly_km2) / poly_km2 < 0.01


def test_non_water_hexes_track_statcan_land_area(national):
    """Polygons include inland water; majority-water hexes are 'water'. Non-water vs LANDAREA within 6%."""
    pr = json.load(open(os.path.join(PROC, "boundaries", "pr_2021.geojson"), encoding="utf-8"))["features"]
    land_km2 = sum(f["properties"]["LANDAREA"] for f in pr)
    nonwater = sum(1 for h in national["hexes"] if h["biome"] not in ("water", None))
    expected = land_km2 / national["meta"]["hex_area_km2"]
    assert abs(nonwater - expected) / expected < 0.06


def test_every_hex_has_province_er_cd_and_valid_biome(national):
    from pipeline.builders.hexgrid import BIOMES

    biomes = set(BIOMES.values())
    for h in national["hexes"]:
        assert h["pr"] and h["er"] and h["cd"], h
        assert h["er"][:2] == h["pr"] and h["cd"][:2] == h["pr"], f"region outside its province: {h}"
        assert h["biome"] in biomes, h
    assert {h["pr"] for h in national["hexes"]} == {"10", "11", "12", "13", "24", "35", "46", "47", "48", "59", "60", "61", "62"}


@pytest.mark.parametrize("city", GOLDEN["canary_cities"], ids=lambda c: c["name"])
def test_canary_city_hex(national, city):
    from pyproj import Transformer

    x, y = Transformer.from_crs("EPSG:4326", "ESRI:102001", always_xy=True).transform(city["lon"], city["lat"])
    h = min(national["hexes"], key=lambda h: (h["x"] - x) ** 2 + (h["y"] - y) ** 2)
    # Coastal cities (Victoria, Iqaluit) sit next to majority-sea cells, which are not land hexes,
    # so the nearest land hex centre can be up to one spacing away.
    assert math.hypot(h["x"] - x, h["y"] - y) <= national["meta"]["spacing_m"]
    codes = {"BC": "59", "AB": "48", "SK": "47", "MB": "46", "ON": "35", "QC": "24", "NS": "12",
             "NL": "10", "YT": "60", "NT": "61", "NU": "62"}
    allowed = {codes[p] for p in city["province"].split("/")}  # Ottawa-Gatineau straddles ON/QC
    assert h["pr"] in allowed, f"{city['name']} hex in province {h['pr']}"


def test_every_cma_ca_has_a_city_hex(national):
    cities = national["cities"]
    assert len(cities) == 152
    assert sum(1 for c in cities.values() if c["cmatype"] == "B") == 41
    land = {(h["q"], h["r"]) for h in national["hexes"]}
    by_q = {(h["q"], h["r"]): h for h in national["hexes"]}
    owners = {h["cma"] for h in national["hexes"] if h["cma"]}
    for uid, c in cities.items():
        assert (c["q"], c["r"]) in land, uid
        assert c["dist_km"] <= national["meta"]["spacing_m"] / 1000, uid
        if uid in owners:  # a CMA/CA that owns hexes must put its marker on one of them (Phase 5)
            assert by_q[(c["q"], c["r"])]["cma"] == uid, f"{uid}: city marker outside its own area"


@pytest.mark.parametrize("name", ["qc_windsor", "bc_coast", "ab_corridor"])
def test_corridor_insets(name):
    d = json.load(open(need(os.path.join(PROC, "hex", f"hex10_{name}.json")), encoding="utf-8"))
    assert d["meta"]["spacing_m"] == 10000 and d["meta"]["count"] == len(d["hexes"]) > 100
    assert d["meta"]["area_check"]["max_rel_dev_pct"] < 0.5
    assert all(h["pr"] and h["er"] and h["cd"] for h in d["hexes"])


# ---------------------------------------------------------------- metrics

@pytest.fixture(scope="module")
def cma():
    return {r["id"]: r for r in json.load(open(need(os.path.join(PROC, "metrics", "cma.json")), encoding="utf-8"))}


def test_cma_gdp_measured_and_ca_gdp_imputed(cma):
    for r in cma.values():
        g = r["metrics"]["gdp_musd"]
        if r["cmatype"] == "B":
            assert g["status"] == "ok" and not g["is_estimated"], r["name"]
        else:
            assert g["status"] == "estimated" and g["is_estimated"], r["name"]


def test_ottawa_gatineau_gdp_is_the_sum_of_its_published_parts(cma):
    z = zipfile.ZipFile(os.path.join(ROOT, "data", "raw", "statcan", "36100468-eng.zip"))
    name = [n for n in z.namelist() if not n.endswith("MetaData.csv")][0]
    parts = [float(r["VALUE"]) for r in csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig"))
             if r["REF_DATE"] == "2022" and r["DGUID"][4:9] == "S0505" and r["DGUID"].endswith("505")]
    assert len(parts) == 2
    assert cma["505"]["metrics"]["gdp_musd"]["value"] == sum(parts)


def test_blocked_metrics_are_never_zero(cma):
    """City-level VC is always blocked (B4). The F10 metrics are blocked until F10 closes; after that a
    region without a value still has no number (N/A), never a zero-fill."""
    f10 = emit.f10_closed()
    for r in cma.values():
        vc = r["metrics"]["vc_per_capita"]
        assert vc["status"] == "blocked" and vc["value"] is None
        for k in ("patents_per_100k", "ip_retention_pct", "federal_reach"):
            m = r["metrics"][k]
            if not f10:
                assert m["status"] == "blocked", (r.get("id"), k)
            if m["status"] != "ok":
                assert m["value"] is None, (r.get("id"), k)


def test_cas_without_institutions_are_na_not_zero(cma):
    sci = json.load(open(os.path.join(ROOT, "data", "raw", "openalex", "cma_distinct_works_2021_2025.json"), encoding="utf-8"))
    with_rows = {r["cmauid"] for r in sci["cmas"]}
    for uid, r in cma.items():
        if uid not in with_rows:
            assert r["metrics"]["science_works_per_100k"]["status"] == "na", r["name"]


def test_uniform_government_rule(cma):
    """N1: every government body in a capital is excluded; the Canadian Space Agency (Longueuil) is not."""
    sci = json.load(open(os.path.join(ROOT, "data", "raw", "openalex", "cma_distinct_works_2021_2025.json"), encoding="utf-8"))
    gov = {v["display_name"] for v in sci["government_excluded"].values()}
    for name in ("Agriculture and Agri-Food Canada", "National Research Council Canada", "Natural Resources Canada",
                 "Department of National Defence", "Public Health Agency of Canada", "Fisheries and Oceans Canada",
                 "Gouvernement du Québec"):
        assert name in gov, name
    assert "Canadian Space Agency" not in gov
    queried = {i for r in sci["cmas"] for i in r["queried_ids"]}
    assert not queried & set(sci["government_excluded"])


def test_top10_share_needs_minimum_works():
    """Re-audit M2: no top-10% share is shown on fewer than MIN_WORKS_FOR_SHARE works."""
    from pipeline.builders.metrics import MIN_WORKS_FOR_SHARE

    for level in ("cma", "er"):
        for r in json.load(open(need(os.path.join(PROC, "metrics", f"{level}.json")), encoding="utf-8")):
            share = r["metrics"].get("science_top10_share_pct")
            works = r["metrics"].get("science_works_2021_2025")
            if share and share["status"] == "ok":
                assert works and works["value"] >= MIN_WORKS_FOR_SHARE, (level, r["name"])


def test_unlocated_institutions_are_never_placed():
    """Re-audit M3: institutions located only to a province/country centroid are not attributed."""
    for fn in ("cma_distinct_works_2021_2025.json", "er_distinct_works_2021_2025.json"):
        d = json.load(open(os.path.join(ROOT, "data", "raw", "openalex", fn), encoding="utf-8"))
        unloc = set(d["unlocated_excluded"])
        names = {v["display_name"] for v in d["unlocated_excluded"].values()}
        assert "Alberta Machine Intelligence Institute" in names
        rows = d.get("cmas") or d.get("ers")
        assert not unloc & {i for r in rows for i in r["queried_ids"]}, fn


def test_science_disclosures_are_in_the_bundle():
    """Re-audit M1: government totals, exclusions and the top-100 cap ship with the site."""
    ctx = json.load(open(need(os.path.join(WEB, "science_context.json")), encoding="utf-8"))
    raw = json.load(open(os.path.join(ROOT, "data", "raw", "openalex", "cma_distinct_works_2021_2025.json"), encoding="utf-8"))
    assert ctx["government"]["records"] == len(raw["government_excluded"])
    assert ctx["government"]["own_works_2021_2025"] == sum(v["own_works_2021_2025"] for v in raw["government_excluded"].values())
    assert ctx["unlocated"]["records"] == len(raw["unlocated_excluded"])
    assert ctx["by_cma"]["505"]["government_records"] > 0, "Ottawa-Gatineau HQ note missing"
    assert ctx["by_er"]["3510"]["government_records"] > 0, "Ottawa ER HQ note missing (re-check M1-ER)"
    # Every ER with science data has a context row (coverage note available).
    er_file = json.load(open(os.path.join(ROOT, "data", "raw", "openalex", "er_distinct_works_2021_2025.json"), encoding="utf-8"))
    assert {r["eruid"] for r in er_file["ers"]} <= set(ctx["by_er"])
    assert ctx["top_n_cap"] == 100


def test_er_science_source_exists_for_most_ers():
    er = json.load(open(need(os.path.join(PROC, "metrics", "er.json")), encoding="utf-8"))
    assert len(er) == 76
    ok = sum(1 for r in er if r["metrics"]["science_works_per_100k"]["status"] == "ok")
    assert ok >= 70


# ---------------------------------------------------------------- scoring rules (synthetic fixtures)

from pipeline.builders import emit  # noqa: E402
from pipeline.builders.score_pipeline import percentiles, track1, track2  # noqa: E402


def test_percentiles_median_is_50_and_ties_share_rank():
    p = percentiles({"a": 1, "b": 2, "c": 3, "d": 4, "e": 5})
    assert p["c"] == 50.0
    t = percentiles({"a": 1, "b": 1, "c": 3})
    assert t["a"] == t["b"]


def test_break_rule_needs_prior_stage_above_50_and_drop_of_20():
    r = track1({"science": 80, "patents": 59.9, "startups": 70, "scaleup": 75})
    assert r["breaks"] == [{"from": "science", "to": "patents", "drop": 20.1}]
    assert r["outcome"]["label"] == "Science ahead of startups"
    assert track1({"science": 50, "patents": 20, "startups": 30, "scaleup": 30})["breaks"] == []  # prior not > 50


def test_ip_leakage_and_outcomes(monkeypatch):
    from pipeline.builders import score_pipeline
    # Audit M3: with CIPO data only, the leakage warning is never raised.
    r = track1({"science": 70, "patents": 65, "startups": 70, "scaleup": 70}, ip_retention_pct=35)
    assert r["outcome"]["label"] == "Chain works" and r["ip_leakage_warning"] is False
    # The rule itself, for when a source with foreign filings and assignments makes it assessable.
    monkeypatch.setattr(score_pipeline, "IP_LEAKAGE_ASSESSABLE", True)
    assert track1({"science": 70, "patents": 65, "startups": 70, "scaleup": 70}, ip_retention_pct=35)["outcome"]["label"] == "Patents leaking abroad"
    monkeypatch.setattr(score_pipeline, "IP_LEAKAGE_ASSESSABLE", False)
    assert track1({"science": 70, "patents": 65, "startups": 70, "scaleup": 70}, ip_retention_pct=45)["outcome"]["label"] == "Chain works"
    assert track1({"science": 70, "patents": 70, "startups": 75, "scaleup": 50})["outcome"]["label"] == "Startups ahead of scaleups"
    assert track1({"science": 30, "patents": 40, "startups": 45, "scaleup": 60})["outcome"]["label"] == "Growth ahead of research"
    assert track1({"science": 40, "patents": 40, "startups": 40, "scaleup": 40})["outcome"]["label"] == "Low across stages / No clear break"


def test_missing_stages_make_outcome_not_computable():
    r = track1({"science": 80, "patents": None, "startups": 40, "scaleup": None})
    assert r["outcome"] == {"label": "not computable", "missing_stages": ["patents", "scaleup"]}
    assert r["breaks"] == []  # science and startups are not adjacent


def test_track2_categories():
    assert track2({"science": 70, "patents": 70, "startups": 70}, 70)["category"]["label"] == "Strong base, strong reach"
    assert track2({"science": 80, "patents": 70, "startups": 60}, 40)["category"]["label"] == "Base ahead of reach"
    assert track2({"science": 35, "patents": 35, "startups": 35}, 70)["category"]["label"] == "Small base"  # < 3 projects
    assert track2({"science": 40, "patents": 40, "startups": 40}, 50)["category"]["label"] == "In line"  # 40 is not < 40
    assert track2({"science": 50, "patents": 50, "startups": 50}, 80, active_projects=3)["category"]["label"] == "Reach ahead of base"
    assert track2({"science": 50, "patents": None, "startups": 50}, None)["category"]["label"] == "not computable"
    assert track2({"science": 50, "patents": None, "startups": 70}, 55)["base_partial"] is True


# ---------------------------------------------------------------- bundle

def test_bundle_validates_and_fits_payload_budget():
    from pipeline.builders.emit import MAX_INITIAL_BYTES, validate

    need(os.path.join(WEB, "hex20.json"))
    report = validate()
    assert report["ok"], report["problems"]
    assert report["initial_payload_bytes"] < MAX_INITIAL_BYTES


def test_layer_gating_follows_spec():
    layers = json.load(open(need(os.path.join(WEB, "layers.json")), encoding="utf-8"))
    f10 = emit.f10_closed()  # these three wait only on F10 (test_stage_inputs checks the gate itself)
    for gated in ("innovation_chain", "federal_reach", "patents_ip"):
        # SPEC §5.8 "closed AND verified" (audit M9): F10 and an independent audit verdict.
        assert layers[gated]["display"] is (f10 and bool(layers[gated].get("audit"))), gated
        if not layers[gated]["display"]:
            assert layers[gated]["reason"], gated
    assert_ai_talent_gate(layers["ai_talent"])
    for shown in ("economy_gdp", "business_density", "terrain", "cluster_beacons"):
        assert layers[shown]["display"] is True


def test_ai_compute_sites_match_source_and_stay_bc_only():
    """Atlas of AI: every BC AI Compass compute record is placed, in BC, with its source and check date."""
    raw = json.load(open(os.path.join(ROOT, "data", "raw", "bcaicompass", "ecosystem.json"), encoding="utf-8"))
    expected = {o["id"] for o in raw["organizations"] if o.get("category") == "Compute & Infrastructure" and o.get("lat") is not None}
    feats = json.load(open(need(os.path.join(WEB, "map_features.json")), encoding="utf-8"))["ai_compute"]
    assert {s["id"] for s in feats["items"]} == expected and expected
    assert all(s["pr"] == "59" and s["source_url"] and s["source_date"] for s in feats["items"])
    assert "CC BY" in feats["credit"]
    layers = json.load(open(os.path.join(WEB, "layers.json"), encoding="utf-8"))
    assert layers["ai_compute"]["display"] is True and "British Columbia" in layers["ai_compute"]["scope"]
    assert_ai_talent_gate(layers["ai_talent"])


def assert_ai_talent_gate(layer):
    """AI talent shows only when every chair on the saved CIFAR roster is placed (stage_inputs.ai_chairs)."""
    path = os.path.join(ROOT, "data", "processed", "inputs", "ai_chairs_audit.json")
    a = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else None
    ready = bool(a and a["chairs_total"] and a["chairs_placed"] == a["chairs_total"])
    assert layer["display"] is ready
    if ready:
        assert "reason" not in layer and str(a["chairs_total"]) in layer["caveats"][0]
    else:
        assert layer["reason"]


def test_cluster_beacons_come_from_saved_pages_and_land_in_their_province():
    """B6: each hub's postal code is re-extracted from the saved page and the hex sits in the FSA's province."""
    import re as _re

    feats = json.load(open(need(os.path.join(WEB, "map_features.json")), encoding="utf-8"))["beacons"]
    assert feats["status"] == "ok" and len(feats["items"]) == 5
    hubs = json.load(open(os.path.join(ROOT, "data", "raw", "clusters", "hubs.extract.json"), encoding="utf-8"))["hubs"]
    for b in feats["items"]:
        html = open(os.path.join(ROOT, hubs[b["name"]]["local_path"]), encoding="utf-8", errors="ignore").read()
        compact = _re.sub(r"\s+", " ", _re.sub(r"<[^>]+>", " ", html))
        assert b["postal_code"].replace(" ", "") in compact.replace(" ", ""), b["name"]
        assert b["pr"] == b["fsa_pruid"], f"{b['name']}: hex province {b['pr']} vs FSA {b['fsa_pruid']}"
        assert b["cma"], f"{b['name']}: head office not in a CMA/CA"


def test_provenance_inputs_are_hashed_in_manifest():
    prov = json.load(open(need(os.path.join(WEB, "provenance.json")), encoding="utf-8"))
    assert prov["inputs"] and all(p["in_manifest"] and p["sha256"] for p in prov["inputs"])
