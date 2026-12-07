"""Patents & IP stage from CIPO open data (snapshot 2024-10-11), no network.

Counts Canadian patent applications (filed with CIPO) by their inventors' postal address (home or workplace: many
inventors give an employer, university or agent address), and how many of them are owned in Canada:

  patents      applications filed 2017-2021 with at least one inventor in the place, counted fractionally:
               each application is 1, split equally among all its inventors (Canadian or not); a Canadian
               inventor's fraction goes to places through the postal-area weights (F10). Annual mean.
  retained     of those fractional counts, the share whose CURRENT owners (OWNR with no ownership end date;
               applicants when no owner is listed) include at least one Canadian party. A patent sold to a
               foreign buyer after filing counts as not retained. Audit M3 (qa/VERIFICATION_REPORT.md §17): this mostly
               measures who FILED (a Canadian applicant), so it is shown as the "Canadian-owned share", not retention.
  transferred  of the fractional counts with a Canadian applicant at filing, the share whose current owners include
               no Canadian party: inventions that passed to foreign owners after filing.

Window: filing years 2017-2021. 2022 is incomplete (PCT applications may enter Canada up to 30 months after
first filing) and 2023 is nearly empty in this snapshot. Covers filings with CIPO only: Canadians who file
only abroad are not counted (USPTO / REGPAT remain blocked, data/ISSUES.md).

Writes data/processed/inputs/patents.json and patents_audit.json. Inventor and owner names are never stored.

Usage:  .venv\\Scripts\\python -m pipeline.builders.patents
"""
import csv
import io
import json
import os
import re
import sys
import zipfile
from collections import defaultdict

from pipeline.builders import fsa_fallback

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CIPO = os.path.join(ROOT, "data", "raw", "cipo")
OUT = os.path.join(ROOT, "data", "processed", "inputs")
YEARS = range(2017, 2022)
POSTAL = re.compile(r"^([A-Z]\d[A-Z])\s?\d[A-Z]\d$")


def rows(name):
    """CIPO files are pipe-delimited with no quoting: '"' is literal text (THE "N.L." SYNDICATE, King"s Road).
    Every line has the header's column count (checked on all four files, 2026-12-03); a row that does not
    stops the build rather than shifting columns."""
    z = zipfile.ZipFile(os.path.join(CIPO, name))
    with z.open(z.infolist()[0]) as f:
        r = csv.reader(io.TextIOWrapper(f, encoding="utf-8", newline=""), delimiter="|", quoting=csv.QUOTE_NONE)
        width = len(next(r))
        for row in r:
            if len(row) != width:
                raise ValueError(f"{name} line {r.line_num}: {len(row)} columns, header has {width}")
            yield row


def filed():
    keep = {}
    for part in ("PT_main_1_to_2000000_2024-10-11.zip", "PT_main_2000001_to_4000000_2024-10-11.zip"):
        for row in rows(part):
            y = row[1][:4]
            if y.isdigit() and int(y) in YEARS:
                keep[row[0]] = int(y)
    return keep


def parties(keep):
    inv = defaultdict(list)          # patent -> [(country, fsa or None)]
    owners = defaultdict(set)        # patent -> countries of current owners
    applicants = defaultdict(set)    # patent -> countries of applicants
    for part in ("PT_interested_party_1_to_2000000_2024-10-11.zip",
                 "PT_interested_party_2000001_to_4000000_2024-10-11.zip"):
        for row in rows(part):
            pn = row[0]
            if pn not in keep:
                continue
            kind, country = row[3], row[17]
            if kind == "INVT":
                m = POSTAL.match((row[16] or "").strip().upper())
                inv[pn].append((country, m.group(1) if m and country == "CA" else None))
            elif kind == "OWNR" and row[6] in ("NULL", ""):
                owners[pn].add(country)
            elif kind == "APPL":
                applicants[pn].add(country)
    return inv, owners, applicants


def build():
    keep = filed()
    inv, owners, applicants = parties(keep)
    weights, fallback = fsa_fallback.placement_weights()  # F10 plus postal areas with no residents (audit M1)
    acc = {"cma": defaultdict(lambda: [0.0, 0.0, 0.0, 0.0]), "er": defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])}
    audit = defaultdict(float)
    for pn, people in inv.items():
        ca = [p for p in people if p[0] == "CA"]
        if not ca:
            continue
        audit["applications_with_canadian_inventor"] += 1
        own = owners.get(pn) or applicants.get(pn) or set()
        retained = "CA" in own
        filed_ca = "CA" in applicants.get(pn, set())
        moved = filed_ca and not retained
        audit["retained_applications"] += retained
        audit["applications_with_canadian_applicant"] += filed_ca
        audit["transferred_abroad_after_filing"] += moved
        audit["no_owner_listed"] += not own
        frac = 1 / len(people)
        for _country, fsa in ca:
            audit["canadian_inventor_fractions"] += frac
            w = weights.get(fsa) if fsa else None
            if w is None:
                audit["fractions_without_usable_postal_code"] += frac
                continue
            audit["fractions_located"] += frac
            if fsa in fallback:
                audit["fractions_located_by_fallback"] += frac
            for lvl in ("cma", "er"):
                for uid, share in w[lvl].items():
                    acc[lvl][uid][0] += frac * share
                    acc[lvl][uid][1] += frac * share * retained
                    acc[lvl][uid][2] += frac * share * filed_ca
                    acc[lvl][uid][3] += frac * share * moved
    n_years = len(YEARS)
    note = (f"CIPO applications filed {YEARS[0]}-{YEARS[-1]}, fractional by inventor, placed by inventor postal "
            "code (home or workplace; population-weighted FSA, F10); annual mean")
    out = {}
    for lvl, d in acc.items():
        out[lvl] = {uid: {"patents_per_year": round(p / n_years, 3), "patents_total": round(p, 3),
                          "retained_share": round(r / p, 4) if p else None,
                          "canadian_applicant_total": round(a, 3), "transferred_share": round(t / a, 4) if a else None,
                          "year": f"{YEARS[0]}-{YEARS[-1]}",
                          "source": "CIPO patent data 2024-10-11", "note": note} for uid, (p, r, a, t) in d.items()}
    audit = {k: round(v, 1) for k, v in audit.items()}
    audit["applications_filed_in_window"] = len(keep)
    audit["located_share"] = round(audit["fractions_located"] / audit["canadian_inventor_fractions"], 4)
    audit["transferred_share_of_canadian_applicant"] = round(
        audit["transferred_abroad_after_filing"] / audit["applications_with_canadian_applicant"], 4)
    return out, audit


def main() -> int:
    out, audit = build()
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "patents.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    with open(os.path.join(OUT, "patents_audit.json"), "w", encoding="utf-8") as f:
        json.dump(audit, f, indent=1)
    print(json.dumps(audit, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
