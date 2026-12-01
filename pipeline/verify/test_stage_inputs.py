"""Chain-stage inputs: stage_inputs.py, fsa_weights.py (F10), patents.py, federal_funding.py, layer gating."""
import json
import os

import pytest

from pipeline.builders import emit, federal_funding, grants

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
INPUTS = os.path.join(ROOT, "data", "processed", "inputs")
FSA = os.path.join(ROOT, "data", "processed", "fsa", "fsa_weights.json")


def load(path):
    if not os.path.exists(path):
        pytest.fail(f"missing build output: {path} (run python -m pipeline.builders.run_phase3)")
    return json.load(open(path, encoding="utf-8"))


@pytest.fixture(scope="module")
def si():
    return load(os.path.join(INPUTS, "stage_inputs.json"))


def test_tricouncil_reconciles_with_the_crosswalk(si):
    rows = load(os.path.join(grants.OUT, "crosswalk.json"))
    expected = sum(r["dollars"] for r in rows if r["council"] in ("NSERC", "SSHRC", "CIHR") and r.get("cmauid")) / 4
    got = sum(v["num"] for v in si["tricouncil_dollars"]["cma"].values())
    assert abs(got - expected) < 100, (got, expected)


def test_research_chairs_are_complete():
    a = load(os.path.join(INPUTS, "chairs_audit.json"))
    assert 2000 < a["chairs_total"] < 2600, "Canada Research Chairs + CERCs paid in one year"
    assert a["chairs_placed"] >= 0.99 * a["chairs_total"]


def test_shares_and_rates_are_in_range(si):
    stem = si["stem_workforce"]["cma"]
    assert len(stem) == 152, "every CMA and CA"
    assert all(0 < r["num"] / r["den"] < 0.5 for r in stem.values())
    assert 30 <= len(si["business_openings"]["cma"]) <= 41
    assert all(r["den"] > 0 for r in si["business_openings"]["cma"].values())


def test_tech_tags_follow_the_rules():
    assert federal_funding.AREAS["quantum"].search("Calcul quantique pour la chimie")
    assert federal_funding.AREAS["semiconductors"].search("Compound semiconductor foundry")
    assert federal_funding.AREAS["ai"].search("Applied machine learning for agriculture")
    assert federal_funding.AI_ACRONYM.search("Scaling an AI platform")
    assert not federal_funding.AI_ACRONYM.search("said the director")  # lower-case 'ai' inside words never counts
    assert not federal_funding.AREAS["quantum"].search("quantity surveying")


def test_f10_layers_follow_the_f10_gate():
    layers = load(os.path.join(ROOT, "web", "public", "data", "layers.json"))
    closed = emit.f10_closed()
    for lid in ("patents_ip", "federal_reach", "tech_funding", "innovation_chain"):
        assert layers[lid]["display"] == closed, lid
        assert layers[lid]["conditions"] == ["F10"]
    regions = load(os.path.join(ROOT, "web", "public", "data", "regions.json"))
    statuses = {r["metrics"]["patents_per_100k"]["status"] for r in regions["cma"]}
    assert statuses == {"blocked"} if not closed else "blocked" not in statuses


def test_fsa_weights_when_built():
    if not os.path.exists(FSA):
        pytest.skip("F10 not built yet: dissemination-block points not downloaded (data/ISSUES.md)")
    w = json.load(open(FSA, encoding="utf-8"))
    for fsa, row in w.items():
        assert abs(sum(row["cma"].values()) + row["outside_cma"] - 1) < 0.01, fsa
    # SPEC F10: Yellowknife's X1A is 0.05% CA by area but mostly CA by population.
    assert w["X1A"]["cma"].get("995", 0) > 0.8
