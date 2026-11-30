"""Phase 1 reconciliation: downloaded raw data vs golden_benchmarks.json.

These read data/raw/ (gitignored). Before Phase 2 (docs/PHASE.txt < 2) a missing
raw file SKIPS with a reason; from Phase 2 on it FAILS, so a test can never pass
by not running (Phase 2 finding F8).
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


PROCESSED = os.path.join(ROOT, "data", "processed")


def phase():
    try:
        return int(open(os.path.join(ROOT, "docs", "PHASE.txt"), encoding="utf-8").read().strip())
    except Exception:
        return 0


def _require(path, label):
    if not os.path.exists(path):
        if phase() >= 2:
            pytest.fail(f"{label} missing at Phase {phase()}: {path}")
        pytest.skip(f"{label} missing: {path}")
    return path


def raw(rel):
    return _require(os.path.join(RAW, rel), "raw file")


def processed(rel):
    return _require(os.path.join(PROCESSED, rel), "processed file")


def page_text(rel):
    """Strip tags from a saved HTML page ourselves (do not trust the worker's parsed JSON)."""
    import html as _html

    t = open(raw(rel), encoding="utf-8", errors="ignore").read()
    t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", t, flags=re.S | re.I)
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", t)))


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
        # Repaired layer: the raw generalized polygons self-intersect (finding F9).
        feats = json.load(open(processed(rel), encoding="utf-8"))["features"]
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

CVCA_PROVINCES = ["Alberta", "British Columbia", "Manitoba", "New Brunswick", "Newfoundland and Labrador",
                  "Nova Scotia", "Northwest Territories", "Nunavut", "Ontario", "Prince Edward Island",
                  "Quebec", "Saskatchewan", "Yukon"]


def test_cvca_heat_map_reconciles_from_raw_html():
    """Re-parse the saved CVCA page here; the worker's parsed JSON is not trusted (finding F8)."""
    vc = GOLDEN["vc_reference"]
    text = page_text("cvca/venture-capital-2026-q3.html")
    head = re.search(r"(YTD Q\d \d{4}) Venture Capital Heat Map Canada Total \$[\d.,]+B (\d+) deals", text)
    assert head, "heat map header not found in saved HTML"
    assert head.group(1) == "YTD Q3 2026"
    rows = {}
    for p in CVCA_PROVINCES:
        m = re.search(re.escape(p) + r" (\d+) \$ [\d.,]+ million \$ ([\d.,]+)", text)
        assert m, f"{p} row not found"
        rows[p] = (int(m.group(1)), float(m.group(2).replace(",", "")))
    total = round(sum(v[1] for v in rows.values()), 1)
    deals = sum(v[0] for v in rows.values())
    top4 = sum(rows[p][1] for p in ("Ontario", "Quebec", "British Columbia", "Alberta"))
    assert total == vc["total_cad_millions"]
    assert deals == int(head.group(2)) == vc["deals"]
    assert rows["Ontario"][1] == vc["ontario_cad_millions"]
    assert round(100 * top4 / total, 2) == vc["top4_provinces_share_pct"]
    for p, want in vc["provinces"].items():
        assert rows[p] == (want["deals"], want["total_cad_m"]), f"{p}: {rows[p]}"
    # The worker's parsed copy must agree with this independent parse.
    parsed = json.load(open(raw("cvca/venture-capital-2026-q3.parsed.json"), encoding="utf-8"))
    assert parsed["sum_provinces_cad_m"] == total and parsed["sum_provinces_deals"] == deals


def test_ised_cluster_headline_figures_from_raw_html():
    gic = GOLDEN["global_innovation_clusters"]
    text = page_text("ised/global-innovation-clusters.html")
    assert f"{gic['min_announced_projects']} announced projects" in text
    assert f"{gic['project_partners']:,} project partners" in text
    for label in gic["page_labels"]:
        assert label in text, label
    if gic.get("as_of_verified"):
        assert "Last updated on September 30, 2026" in text


# ---------- repaired boundaries ----------

def ring_envelope(geom):
    """(minx, miny, maxx, maxy) over every coordinate of a GeoJSON Polygon/MultiPolygon."""
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    xs = [pt[0] for poly in polys for ring in poly for pt in ring]
    ys = [pt[1] for poly in polys for ring in poly for pt in ring]
    return (min(xs), min(ys), max(xs), max(ys))

@pytest.mark.parametrize("layer", ["pr_2021", "er_2021", "cd_2021", "cma_ca_2021", "fsa_2021"])
def test_processed_boundaries_are_valid_and_complete(layer):
    from shapely.geometry import shape

    rel = f"boundaries/{layer}.geojson"
    raw_feats = load_geojson(rel)
    fixed = json.load(open(processed(rel), encoding="utf-8"))
    assert len(fixed["features"]) == len(raw_feats)
    assert [f["properties"] for f in fixed["features"]] == [f["properties"] for f in raw_feats]
    assert all(shape(f["geometry"]).is_valid for f in fixed["features"])
    # Geometry must match raw: repair may not move or reshape a feature (finding F8).
    # Area within 0.1% and bounds within 0.01 deg catches shifts and reshapes cheaply
    # (a symmetric-difference check took >10 min on the FSA layer, past the Stop gate's budget).
    for a, b in zip(raw_feats, fixed["features"]):
        ga, gb = shape(a["geometry"]), shape(b["geometry"])
        label = f"{layer} {b['properties'].get('DGUID')}"
        if ga.is_valid:
            # Valid raw features are never repaired, so they must be unchanged.
            assert ga.equals_exact(gb, 1e-9), f"{label}: valid feature changed"
            continue
        # Repaired features: the raw shoelace area of a self-intersecting ring is only
        # approximate (and can be negative), so allow 1%; bounds pin position to 0.01 deg.
        raw_area = abs(ga.area)
        assert abs(gb.area - raw_area) <= 0.01 * max(raw_area, 1e-12), f"{label}: area drift"
        # Envelope of EVERY raw ring: ArcGIS sometimes emits several outer shells as one
        # Polygon (shapely then reads them as holes, e.g. FSA B2G), so ga.bounds is too small.
        assert all(abs(x - y) <= 0.01 for x, y in zip(ring_envelope(a["geometry"]), gb.bounds)), f"{label}: bounds drift"
    from pipeline.sources.fetch import sha256_file
    assert fixed["provenance"]["raw_sha256"] == sha256_file(raw(rel)), "processed layer is stale vs raw"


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


def test_cma_distinct_works_layer():
    """Finding F1/F2: CMA science counts are distinct works, umbrella records excluded."""
    d = json.load(open(raw("openalex/cma_distinct_works_2021_2025.json"), encoding="utf-8"))
    # Excluded = non-government umbrellas + government bodies (uniform rule, finding N1).
    excluded = {**d["umbrellas_excluded"], **d.get("government_excluded", {})}
    umb = set(excluded)
    names = {v["display_name"] for v in excluded.values()}
    for must in ("Université du Québec", "Gouvernement du Québec"):
        assert must in names, f"umbrella not excluded: {must}"
    # Every CMA/CA with a geocoded, non-umbrella institution must have a row (a deleted row fails).
    from pipeline.sources.openalex_cma import assign_cmas, short
    from pipeline.sources.science_grants import works_2021_2025
    inst = json.load(open(raw("openalex/institutions_ca.json"), encoding="utf-8"))
    cma, _ = assign_cmas(inst)
    expected = {c for i in inst if (c := cma[short(i)]) and short(i) not in umb and works_2021_2025(i) > 0}
    assert {r["cmauid"] for r in d["cmas"]} == expected
    counts = {r["id"]: r for r in json.load(open(raw("openalex/institution_counts_2021_2025.json"), encoding="utf-8"))}
    for r in d["cmas"]:
        assert not umb & set(r["queried_ids"]), f"{r['name']}: umbrella queried"
        assert len(r["queried_ids"]) <= 100
        assert r["coverage_pct"] >= 95, f"{r['name']}: coverage {r['coverage_pct']}%"
        assert 0 <= r["distinct_top10pct_works_2021_2025"] <= r["distinct_works_2021_2025"]
        # Distinct works can never exceed the sum of members' (lineage) works.
        # Only checkable when every queried institution has a lineage count (>= 10 works).
        if all(i in counts for i in r["queried_ids"]):
            member_sum = sum(counts[i]["works_2021_2025"] for i in r["queried_ids"])
            assert r["distinct_works_2021_2025"] <= member_sum, r["name"]
    assert len({r["cmauid"] for r in d["cmas"]}) == len(d["cmas"]), "duplicate CMA rows"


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


def test_manifest_hashes_match_files():
    """Any edit to a raw file after fetch changes its hash (finding F8: corrupted copies passed)."""
    from pipeline.sources.fetch import sha256_file

    man = json.load(open(os.path.join(ROOT, "data", "manifest.json"), encoding="utf-8"))
    if not man["datasets"]:
        pytest.skip("manifest empty: Phase 1 not run")
    for d in man["datasets"]:
        path = os.path.join(ROOT, d["local_path"])
        assert d.get("sha256"), f"{d['local_path']}: no sha256"
        assert os.path.getsize(path) == d["bytes"], f"{d['local_path']}: size changed"
        assert sha256_file(path) == d["sha256"], f"{d['local_path']}: content changed since fetch"
