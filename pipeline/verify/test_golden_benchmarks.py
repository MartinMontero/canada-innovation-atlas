"""Shape and consistency checks for golden_benchmarks.json.

These verify the benchmark file itself, not the live data. Reconciling
against primary sources is a Phase 2 job, and unverified entries must stay
flagged as unverified.
"""
import json
import os

import pytest

PATH = os.path.join(os.path.dirname(__file__), "golden_benchmarks.json")


@pytest.fixture(scope="module")
def golden():
    with open(PATH, "r", encoding="utf-8") as fh:
        return json.load(fh)


def test_geographic_counts_match_spec(golden):
    geo = golden["geographic_completeness"]
    assert geo["provinces_territories"]["expected"] == 13
    assert geo["economic_regions"]["expected"] == 76
    assert geo["census_divisions"]["expected"] == 293
    assert geo["cmas"]["expected"] == 41
    assert geo["cas"]["expected"] == 111
    assert geo["urban_regions_total"]["expected"] == geo["cmas"]["expected"] + geo["cas"]["expected"] == 152


def test_sixteen_unique_canary_cities_cover_all_pt_units(golden):
    cities = golden["canary_cities"]
    names = [c["name"] for c in cities]
    assert len(cities) == 16
    assert len(set(names)) == 16
    provs = {c["province"] for c in cities}
    # Every province/territory must be represented (ON/QC share one city).
    for code in ["BC", "AB", "SK", "MB", "ON", "QC", "NS", "NL", "YT", "NT", "NU"]:
        assert any(code in p.split("/") for p in provs), code


def test_global_innovation_clusters(golden):
    gic = golden["global_innovation_clusters"]
    assert gic["count"] == len(gic["names"]) == 5
    assert gic["min_announced_projects"] == 718


def test_vc_reference_is_labelled_as_ytd_not_q3(golden):
    vc = golden["vc_reference"]
    assert vc["total_cad_millions"] == 4301.6
    assert vc["deals"] == 397
    assert "NOT Q3 alone" in vc["period"]


def test_verified_claims_cite_evidence(golden):
    # Guard against marking claims as confirmed without saying what confirmed them.
    for key in ("vc_reference", "global_innovation_clusters"):
        block = golden[key]
        assert isinstance(block["verified"], bool)
        if block["verified"]:
            assert block.get("evidence", "").startswith("data/raw/"), key
    for name, block in golden["geographic_completeness"].items():
        if block["verified"] and name != "urban_regions_total":
            assert block.get("evidence", "").startswith("data/raw/"), name
    assert isinstance(golden["canary_cities_verified"], bool)


def test_canary_cities_have_coordinates(golden):
    for c in golden["canary_cities"]:
        assert -142 < c["lon"] < -52 and 41 < c["lat"] < 84, c["name"]
        assert len(c["pruid"]) == 2


def test_gdp_tolerance_and_imputation_flag(golden):
    # 0.01%: tight enough that dropping any CMA fails (Phase 2 finding F8; was 2%).
    assert golden["national_bounds"]["gdp_reconciliation"]["cma_plus_noncma_vs_provincial_tolerance_pct"] == 0.01
    assert golden["imputation_rules"]["ca_gdp_is_estimated"] is True
