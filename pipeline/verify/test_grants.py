"""Grant crosswalk (pipeline/builders/grants.py): SPEC F5, F6, F7."""
import json
import os

import pytest

from pipeline.builders import grants

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "data", "processed", "grants")


def load(name):
    path = os.path.join(OUT, name)
    if not os.path.exists(path):
        pytest.fail(f"missing build output: {path} (run python -m pipeline.builders.grants)")
    return json.load(open(path, encoding="utf-8"))


@pytest.fixture(scope="module")
def ref():
    return grants.reference()


def test_f5_match_rate_per_council():
    audit = load("audit.json")
    assert set(audit) == {"NSERC", "SSHRC", "TIPS", "CIHR"}  # F7: TIPS kept apart from SSHRC
    for council, a in audit.items():
        assert a["fiscal_years"] == ["2021-22", "2022-23", "2023-24", "2024-25"], council  # F7 common window
        by = a["dollars_by_outcome"]
        named = a["dollars_total"] - by.get("outside Canada", 0) - by.get("no institution named", 0)
        matched = by.get("placed", 0) + by.get("matched, located only to a province", 0)
        assert abs(a["match_rate_named_canadian"] - matched / named) < 1e-4, council
        assert a["f5_pass"] == (a["match_rate_named_canadian"] >= 0.98)
        assert a["f5_pass"], f"{council}: {a['match_rate_named_canadian']:.2%} < 98%"
        assert abs(sum(by.values()) - a["dollars_total"]) < 1.0, "every dollar has an outcome (none dropped)"


def test_every_match_has_a_method_and_a_known_institution(ref):
    by_id, _ = ref
    for r in load("crosswalk.json"):
        if r.get("openalex_id"):
            assert r["openalex_id"] in by_id
            assert r["method"].split(" (")[0] in {"exact", "variant", "hand"}, r


def test_hand_crosswalk_points_at_real_institutions(ref):
    by_id, _ = ref
    assert not [k for k, v in grants.HAND.items() if v not in by_id]


def test_matching_rules(ref):
    by_id, index = ref
    assert grants.match("The University of British Columbia", by_id, index) == ("I141945490", "exact")
    assert grants.match("Western University (The University of Western Ontario)", by_id, index)[1] == "variant"
    assert grants.match("Grantee", by_id, index) == (None, "no institution named")
    assert grants.match("Direct payment to individual inside Canada", by_id, index) == (None, "no institution named")
    # Two records share the name: only the city written in the payee name may choose one.
    iid, method = grants.match("TELUS World of Science - Edmonton", by_id, index)
    assert (by_id[iid]["geo"]["city"], method) == ("Edmonton", "variant (city in name)")
    assert grants.match("Telus World of Science", by_id, index) == (None, "ambiguous name")


def test_files_are_read_with_their_own_character_set(tmp_path):
    p = tmp_path / "x.csv"
    p.write_bytes("Université Laval".encode("cp1252"))
    assert grants.read_text(str(p)) == "Université Laval"
    p.write_bytes("Université Laval".encode("utf-8"))
    assert grants.read_text(str(p)) == "Université Laval"


def test_no_personal_names_stored():
    rows = load("crosswalk.json")
    assert {k for r in rows for k in r} <= {"council", "payee", "dollars", "where", "outcome", "openalex_id",
                                           "openalex_name", "method", "cmauid", "eruid"}
