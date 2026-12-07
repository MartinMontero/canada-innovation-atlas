"""Checks on the Ask corpus (spec section 5.4)."""
import json
import os

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CORPUS = os.path.join(ROOT, "data", "processed", "chat", "corpus.jsonl")
DATA = os.path.join(ROOT, "web", "public", "data")
FIELDS = ["id", "kind", "lang", "title", "text", "url", "vintage", "region", "level", "measure", "layer", "status",
          "value", "licence", "hash"]


@pytest.fixture(scope="module")
def corpus():
    with open(CORPUS, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _load(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as fh:
        return json.load(fh)


def test_fields_ids_and_hashes(corpus):
    assert corpus, "corpus is empty"
    ids = [e["id"] for e in corpus]
    assert len(ids) == len(set(ids))
    assert ids == sorted(ids)
    for e in corpus:
        assert list(e) == FIELDS, e["id"]
        assert e["kind"] in ("card", "method", "policy") and e["lang"] in ("en", "fr")
        assert e["text"].strip() and e["url"].strip() and e["licence"].strip() and len(e["hash"]) == 64


def test_card_values_are_in_the_bundle(corpus):
    regions = _load("regions.json")
    by = {lvl: {r["id"]: r for r in regions[lvl]} for lvl in ("cma", "er", "pr")}
    for e in corpus:
        if e["kind"] != "card" or e["measure"] == "chain":
            continue
        m = by[e["level"]][e["region"]]["metrics"].get(e["measure"])
        if e["status"] in ("ok", "estimated"):
            assert m and m["value"] == e["value"], e["id"]
        else:
            assert e["value"] is None, e["id"]


def test_no_card_for_hidden_layers(corpus):
    layers = _load("layers.json")
    for e in corpus:
        if e["kind"] == "card" and e["layer"]:
            assert layers[e["layer"]]["display"] is True, e["id"]


def test_policy_entries_have_https_source(corpus):
    for e in corpus:
        if e["kind"] == "policy":
            assert e["url"].startswith("https://"), e["id"]


def test_passages_fit_the_embedding_input(corpus):
    for e in corpus:
        assert len(e["text"].split()) <= 450, e["id"]


# --- fix round 1: vintage, URL form, estimated marker ---
import re  # noqa: E402

CARD_SOURCES = ("data/regions.json", "data/scores.json")  # bundle file a card's number comes from
DOC_URL = re.compile(r"^docs/[A-Za-z0-9_.\-]+\.md(#[a-z0-9\-]+)?$")


def vintage_violations(entries):
    """Ids whose vintage is empty where it must not be: policy, and cards with an ok/estimated value."""
    bad = []
    for e in entries:
        needs = e["kind"] == "policy" or (
            e["kind"] == "card" and e["measure"] != "chain" and e["status"] in ("ok", "estimated"))
        if needs and not (e["vintage"] or "").strip():
            bad.append(e["id"])
    return bad


def url_violations(entries):
    bad = []
    for e in entries:
        u = e["url"]
        if not u or u != u.strip() or " " in u:
            ok = False
        elif e["kind"] == "policy":
            ok = u.startswith("https://") and len(u) > len("https://")
        elif e["kind"] == "card":
            ok = u in CARD_SOURCES or u.startswith("https://")
        else:
            ok = u == "./" or bool(DOC_URL.match(u)) or u.startswith("https://")
        if not ok:
            bad.append(e["id"])
    return bad


def estimated_violations(entries):
    return [e["id"] for e in entries if e["kind"] == "card" and e["status"] == "estimated" and "≈" not in e["text"]]


def test_vintage_required_where_a_value_is_shown(corpus):
    assert vintage_violations(corpus) == []


def test_urls_are_well_formed(corpus):
    assert url_violations(corpus) == []


def test_estimated_cards_carry_the_approx_prefix(corpus):
    assert estimated_violations(corpus) == []


def test_the_checks_catch_broken_entries(corpus):
    card = next(e for e in corpus if e["kind"] == "card" and e["status"] == "estimated")
    pol = next(e for e in corpus if e["kind"] == "policy")
    meth = next(e for e in corpus if e["kind"] == "method")
    assert vintage_violations([{**card, "vintage": ""}, {**pol, "vintage": " "}]) == [card["id"], pol["id"]]
    for bad in ("", " ", "data/foo.json", "http://x.ca/a"):
        assert url_violations([{**pol, "url": bad}]) == [pol["id"]], bad
        assert url_violations([{**meth, "url": bad}]) == [meth["id"]], bad
    assert url_violations([{**card, "url": "data/foo.json"}]) == [card["id"]]
    assert estimated_violations([{**card, "text": card["text"].replace("≈", "")}]) == [card["id"]]
