"""Phase 1 reconciliation: downloaded raw data vs golden_benchmarks.json.

These read data/raw/ (gitignored). On a clone without Phase 1 downloads they
SKIP with a reason rather than pass; Phase 2 requires them to run and pass.
"""
import csv
import io
import json
import os
import re
import zipfile

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RAW = os.path.join(ROOT, "data", "raw")
GOLDEN = json.load(open(os.path.join(os.path.dirname(__file__), "golden_benchmarks.json"), encoding="utf-8"))


def raw(rel):
    path = os.path.join(RAW, rel)
    if not os.path.exists(path):
        pytest.skip(f"Phase 1 raw file missing: data/raw/{rel}")
    return path


def load_geojson(rel):
    with open(raw(rel), encoding="utf-8") as fh:
        return json.load(fh)["features"]


def statcan_rows(pid8):
    z = zipfile.ZipFile(raw(f"statcan/{pid8}-eng.zip"))
    name = [n for n in z.namelist() if not n.endswith("MetaData.csv")][0]
    return list(csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig")))


def norm(name):
    """Normalize dashes/spaces and drop StatCan's '(Ontario part / partie de l'Ontario)' suffixes."""
    name = re.sub(r"\s*\([^)]*part[^)]*\)\s*$", "", name or "", flags=re.I)
    return re.sub(r"\s+", " ", re.sub(r"[–—-]", "-", name)).strip().lower()


# ---------- geography ----------

def test_province_territory_count():
    feats = load_geojson("boundaries/pr_2021.geojson")
    assert len({f["properties"]["PRUID"] for f in feats}) == GOLDEN["geographic_completeness"]["provinces_territories"]["expected"]


def test_economic_region_count():
    feats = load_geojson("boundaries/er_2021.geojson")
    assert len({f["properties"]["ERUID"] for f in feats}) == GOLDEN["geographic_completeness"]["economic_regions"]["expected"]


def test_census_division_count():
    feats = load_geojson("boundaries/cd_2021.geojson")
    assert len({f["properties"]["CDUID"] for f in feats}) == GOLDEN["geographic_completeness"]["census_divisions"]["expected"]


def test_cma_and_ca_counts():
    feats = load_geojson("boundaries/cma_ca_2021.geojson")
    by_uid = {f["properties"]["CMAUID"]: f["properties"]["CMATYPE"] for f in feats}
    geo = GOLDEN["geographic_completeness"]
    assert sum(1 for t in by_uid.values() if t == "B") == geo["cmas"]["expected"]
    assert sum(1 for t in by_uid.values() if t in ("D", "K")) == geo["cas"]["expected"]


@pytest.fixture(scope="module")
def polygons():
    from shapely.geometry import shape
    from shapely.strtree import STRtree

    out = {}
    for key, rel, field in (("pr", "boundaries/pr_2021.geojson", "PRUID"),
                            ("cma", "boundaries/cma_ca_2021.geojson", "CMANAME")):
        feats = load_geojson(rel)
        geoms = [shape(f["geometry"]) for f in feats]
        out[key] = (STRtree(geoms), geoms, [f["properties"][field] for f in feats])
    return out


def locate(polys, key, lon, lat):
    from shapely.geometry import Point

    tree, geoms, labels = polys[key]
    pt = Point(lon, lat)
    return [labels[i] for i in tree.query(pt) if geoms[i].covers(pt)]


@pytest.mark.parametrize("city", GOLDEN["canary_cities"], ids=lambda c: c["name"])
def test_canary_city_point_in_polygon(polygons, city):
    prs = locate(polygons, "pr", city["lon"], city["lat"])
    assert city["pruid"] in prs, f"{city['name']} landed in PRUID {prs}"
    cmas = [norm(n) for n in locate(polygons, "cma", city["lon"], city["lat"])]
    if city["expected_cma_ca"] is None:
        assert cmas == [], f"{city['name']} unexpectedly inside {cmas}"
    else:
        assert norm(city["expected_cma_ca"]) in cmas, f"{city['name']} landed in {cmas}"


def test_population_table_has_41_cmas_and_111_cas():
    """Independent second source for the CMA/CA counts: 17-10-0148-01 (2021 boundaries).

    DGUID type S0503 = CMA, S0504 = CA. Rows are filtered with the strict
    'Total -' rule, so a label such as 'Total - gender' is matched exactly.
    """
    from pipeline.sources.statcan_parse import is_total_row

    rows = statcan_rows("17100148")
    latest = max(r["REF_DATE"] for r in rows)
    sel = [r for r in rows if r["REF_DATE"] == latest and is_total_row(r["Gender"]) and r["Age group"] == "All ages"]
    cmas = {r["GEO"] for r in sel if r["DGUID"][4:9] == "S0503"}
    cas = {r["GEO"] for r in sel if r["DGUID"][4:9] == "S0504"}
    geo = GOLDEN["geographic_completeness"]
    assert len(cmas) == geo["cmas"]["expected"]
    assert len(cas) == geo["cas"]["expected"]
    assert all(r["VALUE"] for r in sel if r["DGUID"][4:9] in ("S0503", "S0504")), "suppressed CMA/CA population cell"


# ---------- GDP ----------

PROVINCES = ["Newfoundland and Labrador", "Prince Edward Island", "Nova Scotia", "New Brunswick", "Quebec",
             "Ontario", "Manitoba", "Saskatchewan", "Alberta", "British Columbia", "Yukon",
             "Northwest Territories", "Nunavut"]


def test_cma_plus_noncma_gdp_matches_provincial_total_within_table():
    rule = GOLDEN["national_bounds"]["gdp_reconciliation"]
    year = rule["reference_year"]
    rows = [r for r in statcan_rows("36100468") if r["REF_DATE"] == str(year)]
    assert rows, f"no {year} rows in 36-10-0468-01"
    val = {r["GEO"]: float(r["VALUE"]) for r in rows if r["VALUE"]}
    checked = 0
    for p in PROVINCES:
        parts = [v for g, v in val.items() if g.endswith(", " + p) or f", {p} part" in g]
        if not parts:
            continue  # no CMAs in this province/territory: the table carries the total only
        diff = abs(sum(parts) - val[p]) / val[p] * 100
        assert diff <= rule["cma_plus_noncma_vs_provincial_tolerance_pct"], f"{p}: {diff:.3f}%"
        checked += 1
    assert checked >= 9


def test_gdp_table_is_millions_of_dollars():
    rows = statcan_rows("36100468")
    assert {r["SCALAR_FACTOR"] for r in rows} == {"millions"}


# ---------- release dates (StatCan cube metadata) ----------

def test_statcan_release_dates_match_benchmarks():
    meta = json.load(open(raw("statcan/_cube_metadata.json"), encoding="utf-8"))
    by_pid = {t["pid"]: (t.get("metadata") or {}) for t in meta["tables"]}
    for pid, date in GOLDEN["statcan_release_dates"].items():
        if pid.startswith("_"):
            continue
        assert (by_pid[pid].get("release_time") or "").startswith(date), f"{pid}: {by_pid[pid].get('release_time')}"


# ---------- VC and clusters ----------

def test_cvca_heat_map_reconciles():
    vc = GOLDEN["vc_reference"]
    parsed = json.load(open(raw("cvca/venture-capital-2026-q3.parsed.json"), encoding="utf-8"))
    assert parsed["period"] == "YTD Q3 2026"
    assert parsed["provinces_parsed"] == 13
    assert parsed["sum_provinces_cad_m"] == vc["total_cad_millions"]
    assert parsed["sum_provinces_deals"] == parsed["canada_deals"] == vc["deals"]
    assert parsed["provinces"]["Ontario"]["total_cad_m"] == vc["ontario_cad_millions"]
    assert parsed["top4_share_pct"] == vc["top4_provinces_share_pct"]


def test_ised_cluster_headline_figures():
    gic = GOLDEN["global_innovation_clusters"]
    snippets = json.load(open(raw("ised/global-innovation-clusters.snippets.json"), encoding="utf-8"))["snippets"]
    text = " ".join(s["context"] for s in snippets)
    assert f"{gic['min_announced_projects']} announced projects" in text
    for label in gic["page_labels"]:
        assert label in text, label


# ---------- OpenAlex ----------

def test_openalex_institutions_are_canadian_with_coordinates():
    inst = json.load(open(raw("openalex/institutions_ca.json"), encoding="utf-8"))
    assert len(inst) > 1000
    assert all(i.get("country_code") == "CA" for i in inst)
    assert all((i.get("geo") or {}).get("latitude") is not None for i in inst)


def test_openalex_counts_cover_every_threshold_institution():
    from pipeline.sources.science_grants import MIN_WORKS, works_2021_2025

    inst = json.load(open(raw("openalex/institutions_ca.json"), encoding="utf-8"))
    rows = json.load(open(raw("openalex/institution_counts_2021_2025.json"), encoding="utf-8"))
    expected = {i["id"].rsplit("/", 1)[-1] for i in inst if works_2021_2025(i) >= MIN_WORKS}
    got = {r["id"] for r in rows}
    assert got == expected, f"missing {len(expected - got)}, extra {len(got - expected)}"
    for r in rows:
        assert isinstance(r["works_2021_2025"], int) and isinstance(r["top10pct_works_2021_2025"], int), r["id"]
        assert 0 <= r["top10pct_works_2021_2025"] <= r["works_2021_2025"], r["id"]
        assert r["lat"] is not None and r["lon"] is not None, r["id"]


def test_no_truncated_openalex_group_by_files():
    # Cursor-paged group_by output is key-ordered and was truncated at 10,000 groups.
    for f in ("works_2021_2025_by_institution.json", "top10pct_2021_2025_by_institution.json"):
        assert not os.path.exists(os.path.join(RAW, "openalex", f)), f


# ---------- provenance ----------

def test_manifest_entries_have_provenance_and_exist():
    man = json.load(open(os.path.join(ROOT, "data", "manifest.json"), encoding="utf-8"))
    if not man["datasets"]:
        pytest.skip("manifest empty: Phase 1 not run")
    for d in man["datasets"]:
        for key in ("local_path", "source", "source_url", "fetched_at", "is_estimated", "worker"):
            assert key in d, f"{d.get('local_path')}: missing {key}"
        assert d["source_url"].startswith("https://"), d["local_path"]
        assert os.path.exists(os.path.join(ROOT, d["local_path"])), d["local_path"]
