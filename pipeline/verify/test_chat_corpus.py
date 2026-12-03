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
