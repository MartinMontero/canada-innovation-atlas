"""OECD REGPAT builder (pipeline/builders/regpat.py): Canadian rows, priority years, fractional placement."""
import os

import pytest

from pipeline.builders import regpat

INV = [
    '﻿"pct_nbr"|"internat_appln_nr"|"appln_id"|"inv_name"|"address"|"city"|"postal_code"|"reg_code"|"ctry_code"|"reg_share"|"inv_share"\n',
    '"WO1"|"WO1CA"|1|"Doe, A"|"1 Main St, Waterloo"|"Waterloo"|"N2L"|"CA3530"|"CA"|1|0.5\n',
    '"WO1"|"WO1CA"|1|"Roe, B"|"Paris"|"Paris"|"75"|"FR101"|"FR"|1|0.5\n',
    '"WO2"|"WO2CA"|2|"Poe, C"|"Somewhere, CA"|"X"|""|"CAZZZ"|"CA"|1|1\n',
    '"WO3"|"WO3US"|3|"Moe, D"|"Napa \\"CA\\""|"Napa"|"94558"|"US06055"|"US"|1|1\n',
]


def test_canadian_rows_keep_only_ca_inventors_without_names():
    rows = list(regpat.canadian_rows(INV, "pct_nbr"))
    assert rows == [("WO1", "CA3530", 1.0, 0.5), ("WO2", "CAZZZ", 1.0, 1.0)]
    assert not any("Doe" in str(x) for r in rows for x in r)


def test_malformed_canadian_row_stops_the_build():
    with pytest.raises(ValueError, match="header's 11 columns"):
        list(regpat.canadian_rows(INV[:1] + ['"WO9"|"CA3530"|"CA"|1\n'], "pct_nbr"))


def test_priority_years_join_on_key():
    ipc = ["pct_nbr|prio_year|app_year|IPC\n", "WO1|2021|2022|A61K\n", "WO1|2021|2022|C07D\n",
           "WO2|2024|2025|G06F\n", "WO9|2020|2021|H04L\n"]
    years, conflicts = regpat.priority_years(ipc, "pct_nbr", {"WO1", "WO2"})
    assert years == {"WO1": 2021, "WO2": 2024} and conflicts == 0


def test_aggregate_places_divisions_by_population_and_audits_the_rest():
    weights = {"3530": {"pop": 100, "cma": {"541": 0.8}, "er": {"3530": 1.0}, "outside_cma": 0.2}}
    rows = [["WO1", "CA3530", 1.0, 0.5, 2021],   # placed: 0.5 -> 0.4 to CMA 541, 0.5 to ER 3530
            ["WO2", "CAZZZ", 1.0, 1.0, 2021],    # not regionalised
            ["WO3", "CA3530", 1.0, 1.0, 2024],   # outside the window
            ["WO4", "CA9999", 1.0, 0.25, 2020],  # division not in the weights
            ["WO5", "CA3530", 1.0, 1.0, None]]   # no priority year
    acc, audit = regpat.aggregate(rows, range(2019, 2024), weights)
    assert acc["cma"] == {"541": 0.4} and acc["er"] == {"3530": 0.5}
    assert audit["fractions_in_window"] == 1.8 and audit["fractions_placed"] == 0.5
    assert audit["fractions_not_regionalised"] == 1.0 and audit["fractions_unknown_division"] == 0.2
    assert audit["fractions_without_priority_year"] == 1.0 and audit["fractions_outside_cma"] == 0.1
    assert audit["canada_by_priority_year"] == {"2020": 0.2, "2021": 1.5, "2024": 1.0}


@pytest.mark.skipif(not os.path.exists(os.path.join(regpat.OUT, "regpat.json")), reason="REGPAT not built")
def test_built_output_has_no_personal_fields_and_places_most_inventors():
    import json
    out = json.load(open(os.path.join(regpat.OUT, "regpat.json"), encoding="utf-8"))
    audit = json.load(open(os.path.join(regpat.OUT, "regpat_audit.json"), encoding="utf-8"))
    keys = {k for lvl in out.values() for v in lvl.values() for k in v}
    assert keys <= {"pct_per_year", "pct_total", "pct_year", "pct_note", "epo_per_year", "epo_total", "epo_year",
                    "epo_note", "source"}
    for office in ("pct", "epo"):
        assert audit[office]["placed_share"] >= 0.95
        assert audit[office].get("fractions_unknown_division", 0) == 0
