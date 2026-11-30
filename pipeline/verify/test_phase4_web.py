"""Phase 4: web app inputs and generated findings (CUSTOM_SPEC C7).

The findings text must be reproducible from the metrics, use only layers that may
display, and the web dependencies must be pinned exactly.
"""
import json
import os
import re

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
WEB_DATA = os.path.join(ROOT, "web", "public", "data")
PROC = os.path.join(ROOT, "data", "processed")


def load(path):
    if not os.path.exists(path):
        pytest.fail(f"missing: {path}")
    return json.load(open(path, encoding="utf-8"))


@pytest.fixture(scope="module")
def findings():
    return {f["id"]: f for f in load(os.path.join(WEB_DATA, "findings.json"))}


def test_findings_use_only_displayable_layers(findings):
    layers = load(os.path.join(WEB_DATA, "layers.json"))
    assert findings
    for f in findings.values():
        assert layers[f["layer"]]["display"] is True, f["id"]
        assert f["text"]["en"] and f["text"]["fr"] and f["title"]["fr"], f["id"]


def test_gdp_finding_matches_metrics(findings):
    cma = [r for r in load(os.path.join(PROC, "metrics", "cma.json")) if r["cmatype"] == "B"]
    clean = [r for r in cma if r["metrics"]["gdp_per_capita"]["status"] == "ok"
             and not r["metrics"]["gdp_boundary_flag"]["value"]]
    top = max(clean, key=lambda r: r["metrics"]["gdp_per_capita"]["value"])
    text = findings["gdp_per_capita_top"]["text"]["en"]
    assert top["name"] in text
    assert f"${top['metrics']['gdp_per_capita']['value']:,.0f}" in text
    assert f"among the {len(clean)} CMAs" in text


def test_vc_finding_matches_metrics(findings):
    pr = load(os.path.join(PROC, "metrics", "pr.json"))
    vals = sorted((r["metrics"]["vc_musd"]["value"] for r in pr if r["metrics"]["vc_musd"]["status"] == "ok"), reverse=True)
    share = 100 * sum(vals[:4]) / sum(vals)
    assert f"{share:,.2f}%" in findings["vc_concentration"]["text"]["en"]


def test_gerd_finding_uses_one_common_year(findings):
    pr = load(os.path.join(PROC, "metrics", "pr.json"))
    years = {r["metrics"]["gerd_pct_gdp"]["year"] for r in pr}
    assert len(years) == 1, f"GERD compares different years: {years}"
    assert findings["gerd_range"]["year"] in years


def test_french_findings_use_french_number_format(findings):
    fr = findings["vc_concentration"]["text"]["fr"]
    assert re.search(r"\d,\d{2} %", fr), fr  # decimal comma, space before %


def test_web_dependencies_are_pinned_exactly():
    pkg = load(os.path.join(ROOT, "web", "package.json"))
    for section in ("dependencies", "devDependencies"):
        for name, ver in pkg.get(section, {}).items():
            assert re.fullmatch(r"\d+\.\d+\.\d+", ver), f"{name}@{ver} is not an exact version"
    assert os.path.exists(os.path.join(ROOT, "web", "package-lock.json"))


def test_feedback_target_not_faked():
    cfg = open(os.path.join(ROOT, "web", "src", "config.ts"), encoding="utf-8").read()
    m = re.search(r"FEEDBACK_URL: string \| null = (.+);", cfg)
    assert m, "FEEDBACK_URL missing"
    value = m.group(1).strip()
    assert value == "null" or value.startswith(("\"https://", "\"mailto:")), value
