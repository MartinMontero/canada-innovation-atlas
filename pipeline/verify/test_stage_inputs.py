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


def test_ai_chair_places_follow_the_rule():
    """A chair counts once in each place where it has a Canadian university or institute (owner rule, 2026-12-06)."""
    from pipeline.builders import stage_inputs
    by_id = {"U1": {"display_name": "Uni One", "type": "education"},
             "I1": {"display_name": "Inst One", "type": "facility"},
             "U2": {"display_name": "Uni Two", "type": "education"},
             "NL": {"display_name": "Network Inst", "type": "facility"},
             "CO": {"display_name": "Big Lab Inc", "type": "company"}}
    index = {grants.fold(i["display_name"]): {k} for k, i in by_id.items()}
    cma = {"U1": "462", "I1": "462", "U2": "535", "NL": None, "CO": "535"}
    er = {"U1": "2440", "I1": "2440", "U2": "3530", "CO": "3530"}
    place = lambda affs: stage_inputs.ai_chair_places(affs, by_id, index, {"NL": {}}, cma, er)
    cmas, ers, skipped = place(["Uni One", "Inst One"])
    assert (cmas, ers, skipped) == ({"462"}, {"2440"}, [])
    cmas, _, _ = place(["Inst One", "Uni Two"])
    assert cmas == {"462", "535"}
    cmas, _, skipped = place(["Network Inst", "Big Lab Inc", "Yale University", "Uni Two"])
    assert cmas == {"535"}
    assert [s["reason"] for s in skipped] == ["no city-level location", "not a university or institute",
                                              "no institution match"]


def test_ai_chairs_are_all_placed(si):
    a = load(os.path.join(INPUTS, "ai_chairs_audit.json"))
    roster = load(os.path.join(ROOT, "data", "raw", "cifar", "chairs.extract.json"))
    assert a["chairs_total"] == len(roster["chairs"]) == roster["page_total_rows"]
    assert a["chairs_placed"] == a["chairs_total"]
    rows = si["ai_chairs"]["cma"]
    hist = {int(k): v for k, v in a["chairs_by_cma_count"].items()}  # {number of CMAs a chair is in: chairs}
    assert sum(hist.values()) == a["chairs_total"]
    assert sum(r["num"] for r in rows.values()) == sum(k * v for k, v in hist.items()) == a["cma_placements"]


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


def test_sif_programme_names_match():
    """Audit C1 (qa/VERIFICATION_REPORT.md §17): Proactive Disclosure names SIF agreements by stream."""
    rx = federal_funding.REACH["sif"]
    for name in ("SIF Stream 1- R&D FIS Volet 1- R&D", "SIF Stream3- Attraction", "FSI Volet 2 - Croissance",
                 "Strategic Innovation Fund", "Fonds stratégique pour l'innovation - Programme de soutien"):
        assert rx.search(name), name
    for name in ("Industrial Research Assistance Program", "Strategic Response Fund", "Fiscal Transfer Program"):
        assert not rx.search(name), name


def test_sif_dollars_are_counted():
    a = load(os.path.join(INPUTS, "federal_funding_audit.json"))
    assert a.get("dollars_sif", 0) > 1e9, "SIF commitments missing from federal reach (audit C1)"


def test_megaprojects_are_placed_at_their_named_site():
    """Re-audit R1: an agreement whose own text names its site is placed there, not at the recipient's office."""
    if not os.path.exists(federal_funding.PD):
        pytest.skip("Proactive Disclosure not downloaded")
    sites = federal_funding.named_sites(federal_funding.latest_agreements())  # raises if a quote or place drifts
    assert len(sites) == len(load(federal_funding.SITES)["agreements"])
    assert sites[("ic", "033-2022-2023-Q2-819553")]["cma"] == {"559": 1.0}  # NextStar: Windsor, not Toronto
    assert sites[("ic", "033-2022-2023-Q2-816204")]["cma"] == {"835": 1.0}  # Air Products: Edmonton
    assert "535" not in sites[("ic", "033-2024-2025-Q4-820215")]["cma"]  # IBM: Bromont, not Markham
    assert sites[("ic", "033-2024-2025-Q4-820215")]["er"] == {"2435": 1.0}
    a = load(os.path.join(INPUTS, "federal_funding_audit.json"))
    assert a.get("dollars_placed_at_named_site", 0) > 1e9


def test_zero_funding_is_one_rule():
    """Audit M6: a place with no disclosed agreement of a kind shows 0 with a note, never N/A beside a 0."""
    from pipeline.builders import metrics
    fed = {"cma": {"1": {"reach_total": 4e6, "reach_agreements": 2.0, "tech_total": 0.0, "ai": 0.0, "quantum": 0.0,
                         "semiconductors": 0.0}}, "er": {}}
    with_reach = metrics.stage_metrics("cma", "1", "B", 1e5, 1e5, 1e5, None, None, fed)
    nothing = metrics.stage_metrics("cma", "2", "B", 1e5, 1e5, 1e5, None, None, fed)
    for out in (with_reach, nothing):
        assert out["tech_funding_per_capita"]["status"] == "ok"
        assert out["tech_funding_per_capita"]["value"] == 0
        assert out["tech_funding_per_capita"]["note"].startswith("0: no disclosed agreement")
    assert nothing["federal_reach"]["value"] == 0 and with_reach["federal_reach"]["value"] == 40.0


def test_f10_layers_follow_the_f10_gate():
    layers = load(os.path.join(ROOT, "web", "public", "data", "layers.json"))
    closed = emit.f10_closed()
    for lid in ("patents_ip", "federal_reach", "tech_funding", "innovation_chain"):
        assert layers[lid]["display"] == (closed and bool(layers[lid].get("audit"))), lid
        assert layers[lid]["conditions"] == ["F10"]
    # Audit M9: a layer with data conditions displays only with an independent audit verdict (SPEC §5.8).
    for lid, layer in layers.items():
        if layer["conditions"] and layer["display"]:
            assert layer.get("audit"), f"{lid} displays without an audit verdict"
    regions = load(os.path.join(ROOT, "web", "public", "data", "regions.json"))
    statuses = {r["metrics"]["patents_per_100k"]["status"] for r in regions["cma"]}
    assert statuses == {"blocked"} if not closed else "blocked" not in statuses


def test_audit_keys_name_a_real_verdict():
    """Re-audit R8: a layer's "audit" key must point at a report section that says the layer may display."""
    import re
    layers = load(os.path.join(ROOT, "web", "public", "data", "layers.json"))
    report = open(os.path.join(ROOT, "qa", "VERIFICATION_REPORT.md"), encoding="utf-8").read()
    sections = re.split(r"\n(?=## )", report)
    for lid, layer in layers.items():
        ref = layer.get("audit")
        if not ref or not layer["conditions"]:
            continue
        num = re.search(r"§(\d+)", ref).group(1)
        body = next((s for s in sections if re.match(rf"## {num}[ .]", s)), None)
        assert body, f"{lid}: {ref} has no section in the report"
        # Re-audit S6: the whole line must read exactly so; "may display until" or a longer id does not count.
        lines = {ln.strip().strip("`") for ln in body.splitlines()}
        assert f"VERDICT: {lid} may display" in lines, f"{lid}: {ref} does not clear it"


def test_fsa_weights_when_built():
    if not os.path.exists(FSA):
        pytest.skip("F10 not built yet: dissemination-block points not downloaded (data/ISSUES.md)")
    w = json.load(open(FSA, encoding="utf-8"))
    for fsa, row in w.items():
        assert abs(sum(row["cma"].values()) + row["outside_cma"] - 1) < 0.01, fsa
    # SPEC F10: Yellowknife's X1A is 0.05% CA by area but mostly CA by population.
    assert w["X1A"]["cma"].get("995", 0) > 0.8


def test_city_names_normalise():
    from pipeline.builders.fsa_fallback import norm
    assert norm("TorontoToronto") == norm("Toronto Toronto") == norm("TORONTO, ON") == "toronto"
    assert norm("Montréal Montréal") == "montreal"
    assert norm("Sainte-Anne-des-Plaines") == "sainte anne des plaines"


def test_postal_areas_without_residents_are_placed():
    """Audit M1: business FSAs with no residents are placed by area or by the city on their records."""
    fb = load(os.path.join(ROOT, "data", "processed", "fsa", "fsa_fallback.json"))
    w = load(FSA)
    assert not set(fb) & set(w), "the fallback only covers FSAs with no F10 weight"
    for fsa, cma in (("M5K", "535"), ("M5X", "535"), ("M7A", "535"), ("H4Z", "462"), ("H4T", "462"), ("V7X", "933")):
        assert fb[fsa]["cma"] == {cma: 1.0}, fsa
    for row in fb.values():
        assert abs(sum(row["cma"].values()) + row["outside_cma"] - 1) < 0.01
        assert row["basis"] in ("area", "city")
    pat = load(os.path.join(INPUTS, "patents_audit.json"))
    assert pat["fractions_located_by_fallback"] > 400
