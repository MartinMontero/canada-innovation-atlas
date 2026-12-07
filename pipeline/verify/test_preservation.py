"""Preservation record (pipeline/builders/preservation.py): fixity, formats and the access-copy manifest.

Archivematica's rule, applied here: a checksum is only worth something if it is checked again later.
"""
import hashlib
import json
import os
import shutil

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
WEB = os.path.join(ROOT, "web", "public", "data")
RECORD = os.path.join(WEB, "preservation.json")
PREMIS_TYPES = {"ingestion", "message digest calculation", "fixity check", "format identification", "validation",
                "normalization", "information package creation"}


@pytest.fixture(scope="module")
def rec():
    if not os.path.exists(RECORD):
        pytest.fail("missing web/public/data/preservation.json (run python -m pipeline.builders.preservation)")
    return json.load(open(RECORD, encoding="utf-8"))


def digest(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def test_access_copy_matches_its_manifest(rec):
    listed = {b["path"].removeprefix("data/") for b in rec["bundle"]}
    on_disk = {f for f in os.listdir(WEB) if f.endswith(".json") and f != "preservation.json"}
    assert listed == on_disk, "every published JSON file must be in the preservation manifest"
    for b in rec["bundle"]:
        path = os.path.join(WEB, b["path"].removeprefix("data/"))
        assert os.path.getsize(path) == b["bytes"], b["path"]
        assert digest(path) == b["sha256"], f"{b['path']} changed after the record was made: rebuild it"
    assert rec["summary"]["payload_oxum"] == f"{sum(b['bytes'] for b in rec['bundle'])}.{len(rec['bundle'])}"


def test_every_source_passes_fixity_and_validation(rec):
    manifest = json.load(open(os.path.join(ROOT, "data", "manifest.json"), encoding="utf-8"))["datasets"]
    assert {s["path"] for s in rec["sources"]} == {d["local_path"] for d in manifest}
    bad = [s["path"] for s in rec["sources"] if s["fixity"] != "pass" or not s["validation"]["ok"]]
    assert not bad, bad
    feeding = {i["path"] for i in json.load(open(os.path.join(WEB, "provenance.json"), encoding="utf-8"))["inputs"]}
    assert {s["path"] for s in rec["sources"] if s["feeds_map"]} == feeding


def test_events_use_premis_types_and_succeed(rec):
    agents = {a["id"] for a in rec["agents"]}
    for e in rec["events"]:
        assert e["type"] in PREMIS_TYPES, e["type"]
        assert e["agent"] in agents
        assert e["outcome"] == "success", (e["type"], e.get("failed"))
    assert {"fixity check", "validation", "information package creation"} <= {e["type"] for e in rec["events"]}


def test_check_detects_a_changed_access_file(tmp_path, monkeypatch):
    from pipeline.builders import preservation
    for f in os.listdir(WEB):
        if f.endswith(".json"):
            shutil.copy(os.path.join(WEB, f), tmp_path / f)
    monkeypatch.setattr(preservation, "WEB", str(tmp_path))
    monkeypatch.setattr(preservation, "source_objects", lambda manifest, inputs: [])  # bundle only: fast
    assert preservation.check() == 0
    with open(tmp_path / "layers.json", "a", encoding="utf-8") as f:
        f.write(" ")
    assert preservation.check() == 1


def test_delimited_txt_is_identified_and_validated(tmp_path):
    from pipeline.builders import preservation as pres
    good = tmp_path / "REGIONS.txt"
    good.write_text('"ctry_code"|"reg_code"\n"CA"|"CA1001"\n', encoding="utf-8")
    fmt = pres.identify(str(good))
    assert fmt["mime"] == "text/plain" and fmt["charset"] == "UTF-8"
    assert pres.validate(str(good), "text/plain")[0]
    bad = tmp_path / "one.txt"
    bad.write_text("only one line", encoding="utf-8")
    assert not pres.validate(str(bad), "text/plain")[0]
