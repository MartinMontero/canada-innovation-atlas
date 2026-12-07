"""Phase 3: inputs for the chain stages that do not need postal-code geocoding (no network).

Writes data/processed/inputs/stage_inputs.json:
  {metric: {"cma": {uid: row}, "er": {uid: row}}}, row = {"num", "den"?, "year", "source", "note"}
metrics.py turns these into metric records (and N/A where a place has no row).

  tricouncil_dollars    Science. NSERC + SSHRC + CIHR annual payments, mean of fiscal 2021-22 .. 2024-25,
                        by the paid institution's CMA/CA or ER (grants.py crosswalk, SPEC F5-F7). TIPS
                        programmes (Research Support Fund, CFREF, ...) are not research grants and are left out.
  research_chairs       Science (CUSTOM_SPEC C2). Canada Research Chairs and Canada Excellence Research Chairs
                        paid in fiscal 2024-25 (distinct award ids in the NSERC, SSHRC and CIHR files), by host
                        institution. Equity stipends and other chair programmes are not chairs and are left out.
  business_openings     Startups. 33-10-0270-01 (experimental, seasonally adjusted): business openings over the
                        latest 12 months / mean active businesses, CMAs only (CAs are not published).
  large_employers       Scale-up. 33-10-1176-01: employer business locations with 100 or more employees, CMAs
                        only (F11). A size measure, not a growth measure: no open regional high-growth series
                        exists (33-10-0143-01 is Canada-wide and ends in 2013).
  stem_workforce        Census 2021 (98-10-0454-01): people in STEM occupations (NOC 2021 category A) as a share
                        of all occupations, CMAs and CAs.
  ai_chairs             AI talent. Canada CIFAR AI Chairs from the roster saved from cifar.ca, counted once in
                        each CMA/CA and ER where the chair's card names a Canadian university or institute.

Individual award holders are never stored: only counts and dollars per place.

Usage:  .venv\\Scripts\\python -m pipeline.builders.stage_inputs
"""
import csv
import io
import json
import os
import re
import sys
import zipfile
from collections import defaultdict

from pipeline.builders import grants

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RAW = os.path.join(ROOT, "data", "raw")
OUT = os.path.join(ROOT, "data", "processed", "inputs")


def table(pid8):
    z = zipfile.ZipFile(os.path.join(RAW, "statcan", f"{pid8}-eng.zip"))
    name = [n for n in z.namelist() if not n.endswith("MetaData.csv")][0]
    return csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig"))


def value(r, key="VALUE"):
    v = r.get(key)
    return float(v) if v not in ("", None) else None


# ------------------------------------------------------------------ science

def tricouncil():
    rows = json.load(open(os.path.join(grants.OUT, "crosswalk.json"), encoding="utf-8"))
    years = len(grants.WINDOW)
    out = {"cma": defaultdict(float), "er": defaultdict(float)}
    for r in rows:
        if r["council"] in ("NSERC", "SSHRC", "CIHR") and r["outcome"] == "placed":
            if r.get("cmauid"):
                out["cma"][r["cmauid"]] += r["dollars"] / years
            if r.get("eruid"):
                out["er"][r["eruid"]] += r["dollars"] / years
    note = ("NSERC + SSHRC + CIHR annual payments, mean of fiscal 2021-22 to 2024-25, at the paid institution "
            "(grants.py crosswalk); tri-agency TIPS programmes excluded")
    return {lvl: {u: {"num": round(v, 2), "year": "2021-22 to 2024-25", "source": "NSERC / SSHRC / CIHR award files",
                      "note": note} for u, v in d.items()} for lvl, d in out.items()}


CHAIR = re.compile(r"^(Canada Research Chairs?( - CIHR Funded - Tier [12])?|Canada Excellence Research Chairs?( Program)?)\s*$")


def chair_awards():
    """{(council, payee): set(award ids)} for fiscal 2024-25."""
    y = grants.WINDOW[-1]
    found = defaultdict(set)
    rows = csv.DictReader(io.StringIO(grants.read_text(os.path.join(grants.NSERC_DIR, f"NSERC_FY{y}_Expenditures.csv"))))
    for r in rows:
        if CHAIR.match((r.get("ProgramNameEN") or "").strip()) and (r.get("CountryEN") or "").upper() in ("CANADA", ""):
            found[("NSERC", grants.clean(r.get("Institution-Établissement")))].add(r["ApplicationID"])
    name = next(f for f in os.listdir(grants.SSHRC_DIR) if f"_FY{y}_" in f and "Expenditures" in f)
    rd = csv.DictReader(io.StringIO(grants.read_text(os.path.join(grants.SSHRC_DIR, name))))
    fk = next(k for k in rd.fieldnames if k.replace(" ", "_") == "File_Number")
    for r in rd:
        if CHAIR.match((r.get("Program") or "").strip()) and r.get("Province_EN") != "Outside of Canada":
            found[("SSHRC", grants.clean(r.get("Institution")))].add(r[fk])
    header = None
    for row in grants.xlsx_rows(os.path.join(grants.CIHR_DIR, f"cihr_investments_investissements_irsc_{y}{(y + 1) % 100:02d}.xlsx")):
        if header is None:
            header = {v: k for k, v in row.items()}
            continue
        if not CHAIR.match((row.get(header["ProgramNameEN_NomProgrammeAN"]) or "").strip()):
            continue
        n = grants.clean(row.get(header["InstitutionPaidNameEN_NomEtablissementPayeAN"]) or
                         row.get(header["InstitutionPaidNameFR_NomEtablissementPayeFR"]))
        m = grants.CIHR_PLACE.search(n) or grants.CIHR_ONE_PLACE.search(n)
        if m:
            n = n[:m.start()].strip()
        found[("CIHR", n)].add(row.get(header["FundingReferenceNumber_NumeroReferenceFinancement"]))
    return found


def research_chairs():
    from pipeline.sources.openalex_cma import assign_cmas, assign_ers, unlocated
    by_id, index = grants.reference()
    inst = list(by_id.values())
    cma, _ = assign_cmas(inst)
    er, _ = assign_ers(inst)
    centroid = unlocated(by_id)
    out = {"cma": defaultdict(int), "er": defaultdict(int)}
    total = placed = 0
    unmatched = defaultdict(int)
    for (council, payee), ids in chair_awards().items():
        n = len(ids)
        total += n
        iid, _method = grants.match(payee, by_id, index)
        if iid is None or iid in centroid:
            unmatched[payee] += n
            continue
        placed += n
        if cma.get(iid):
            out["cma"][cma[iid]] += n
        if er.get(iid):
            out["er"][er[iid]] += n
    y = f"{grants.WINDOW[-1]}-{(grants.WINDOW[-1] + 1) % 100:02d}"
    note = f"Canada Research Chairs and Canada Excellence Research Chairs paid in fiscal {y}, by host institution"
    audit = {"chairs_total": total, "chairs_placed": placed,
             "unmatched": sorted(({"payee": k, "chairs": v} for k, v in unmatched.items()), key=lambda x: -x["chairs"])}
    rows = {lvl: {u: {"num": v, "year": y, "source": "NSERC / SSHRC / CIHR award files", "note": note}
                  for u, v in d.items()} for lvl, d in out.items()}
    return rows, audit


# ------------------------------------------------------------------ AI talent

CIFAR_EXTRACT = os.path.join(RAW, "cifar", "chairs.extract.json")
PLACE_KINDS = {"education", "facility", "healthcare"}  # universities, research institutes, research hospitals


def ai_chair_places(affiliations, by_id, index, centroid, cma, er):
    """(CMA uids, ER uids, skipped) for one chair: every Canadian university or institute on its card.

    Owner rule (2026-12-06): place a chair by its university and its institute; a chair counts once per place.
    Companies, universities outside Canada and institutions located only to a province are not places.
    """
    cmas, ers, skipped = set(), set(), []
    for name in affiliations:
        iid, _method = grants.match(name, by_id, index)
        if iid is None:
            skipped.append({"affiliation": name, "reason": "no institution match"})
        elif iid in centroid:
            skipped.append({"affiliation": name, "reason": "no city-level location"})
        elif by_id[iid].get("type") not in PLACE_KINDS:
            skipped.append({"affiliation": name, "reason": "not a university or institute"})
        else:
            if cma.get(iid):
                cmas.add(cma[iid])
            if er.get(iid):
                ers.add(er[iid])
    return cmas, ers, skipped


def ai_chairs():
    """Canada CIFAR AI Chairs per CMA/CA and ER, from the roster saved from cifar.ca (pipeline.sources.atlas_of_ai)."""
    from pipeline.sources.openalex_cma import assign_cmas, assign_ers, unlocated
    if not os.path.exists(CIFAR_EXTRACT):
        return {"cma": {}, "er": {}}, {"chairs_total": 0, "chairs_placed": 0, "cma_placements": 0,
                                       "chairs_by_cma_count": {}, "skipped": []}
    roster = json.load(open(CIFAR_EXTRACT, encoding="utf-8"))
    by_id, index = grants.reference()
    inst = list(by_id.values())
    cma, _ = assign_cmas(inst)
    er, _ = assign_ers(inst)
    centroid = unlocated(by_id)
    out = {"cma": defaultdict(int), "er": defaultdict(int)}
    hist = defaultdict(int)
    skipped = defaultdict(int)
    placed = 0
    for chair in roster["chairs"]:
        cmas, ers, skip = ai_chair_places(chair["affiliations"], by_id, index, centroid, cma, er)
        for u in cmas:
            out["cma"][u] += 1
        for u in ers:
            out["er"][u] += 1
        hist[len(cmas)] += 1
        placed += bool(cmas or ers)
        for s in skip:
            skipped[(s["affiliation"], s["reason"])] += 1
    man = json.load(open(os.path.join(ROOT, "data", "manifest.json"), encoding="utf-8"))["datasets"]
    saved = next(d["fetched_at"] for d in man if d["local_path"] == "data/raw/cifar/chairs_p1.html")
    year = saved[:7]
    note = (f"Canada CIFAR AI Chairs as listed on cifar.ca ({saved[:10]}), at each Canadian university or research "
            "institute named on the chair's card; a chair is counted once per place")
    source = "CIFAR (Canada CIFAR AI Chairs roster)"
    rows = {lvl: {u: {"num": v, "year": year, "source": source, "note": note} for u, v in d.items()}
            for lvl, d in out.items()}
    audit = {"chairs_total": len(roster["chairs"]), "chairs_placed": placed,
             "cma_placements": sum(out["cma"].values()), "roster_saved": saved,
             "chairs_by_cma_count": {str(k): v for k, v in sorted(hist.items())},
             "skipped": sorted(({"affiliation": a, "reason": r, "chairs": n} for (a, r), n in skipped.items()),
                               key=lambda x: (-x["chairs"], x["affiliation"]))}
    return rows, audit


# ------------------------------------------------------------------ startups and scale-up

def business_openings():
    series = defaultdict(dict)
    for r in table("33100270"):
        if r["DGUID"][4:9] != "S0503" or r["Industry"] != "Business sector industries [T004]":
            continue
        meas = r["Business dynamics measure"]
        if meas in ("Opening businesses", "Active businesses") and value(r) is not None:
            series[(r["DGUID"][-3:], meas)][r["REF_DATE"]] = value(r)
    months = sorted({m for s in series.values() for m in s})
    last12 = months[-12:]
    out = {}
    for uid in sorted({u for u, _ in series}):  # sorted: set order varies per run (hash seed)
        op, act = series.get((uid, "Opening businesses"), {}), series.get((uid, "Active businesses"), {})
        if all(m in op and m in act for m in last12):
            opened = sum(op[m] for m in last12)
            active = sum(act[m] for m in last12) / 12
            out[uid] = {"num": opened, "den": round(active, 1), "year": f"{last12[0]} to {last12[-1]}",
                        "source": "33-10-0270-01",
                        "note": "experimental, seasonally adjusted: openings in 12 months per 100 active businesses; "
                                "an opening is any month a business has employees after a month without, so "
                                "seasonal reopenings count (first-time entrants are not published for CMAs)"}
    return {"cma": out, "er": {}}


# Schools, hospitals and government offices are large employers but not scale-ups (audit M7,
# qa/VERIFICATION_REPORT.md §17): they made up 35-50% of 100+-employee locations in some capitals.
PUBLIC_SECTOR = ("Educational services [61]", "Health care and social assistance [62]", "Public administration [91]")


def large_employers():
    big = ("100 to 199 employees", "200 to 499 employees", "500 plus employees")
    total, public = defaultdict(float), defaultdict(float)
    for r in table("33101176"):
        naics = r["North American Industry Classification System (NAICS)"]
        if r["DGUID"][4:9] != "S0503" or r["Employment size"] not in big or value(r) is None:
            continue
        if naics == "Total, all industries [1]":
            total[r["DGUID"][-3:]] += value(r)
        elif naics in PUBLIC_SECTOR:
            public[r["DGUID"][-3:]] += value(r)
    out = {u: v - public[u] for u, v in total.items()}
    note = ("employer business LOCATIONS with 100 or more employees, excluding education (NAICS 61), health care "
            "and social assistance (62) and public administration (91): a size measure, not growth")
    return {"cma": {u: {"num": v, "year": "2026-06", "source": "33-10-1176-01", "note": note} for u, v in out.items()},
            "er": {}}


def stem_workforce():
    occ = "Occupation - STEM and non-STEM - National Occupational Classification (NOC) 2021 (25A)"
    tot = "Visible minority (15):Total - Visible minority[1]"
    stem, allocc = {}, {}
    for r in table("98100454"):
        if (r["DGUID"][4:9] not in ("S0503", "S0504") or r["Generation status (4)"] != "Total - Generation status"
                or r["Age (15A)"] != "Total - Age" or r["Gender (3)"] != "Total - Gender" or r["Statistics (3)"] != "Count"):
            continue
        v = value(r, tot)
        if v is None:
            continue
        if r[occ] == "A - STEM occupations":
            stem[r["DGUID"][-3:]] = v
        elif r[occ] == "All occupations":
            allocc[r["DGUID"][-3:]] = v
    note = "people in STEM occupations (NOC 2021 category A) as a share of all occupations, 2021 Census (25% sample)"
    return {"cma": {u: {"num": stem[u], "den": allocc[u], "year": "2021", "source": "98-10-0454-01", "note": note}
                    for u in stem if allocc.get(u)}, "er": {}}


def main() -> int:
    chairs, chair_audit = research_chairs()
    ai, ai_audit = ai_chairs()
    data = {"tricouncil_dollars": tricouncil(), "research_chairs": chairs, "business_openings": business_openings(),
            "large_employers": large_employers(), "stem_workforce": stem_workforce(), "ai_chairs": ai}
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "stage_inputs.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, "chairs_audit.json"), "w", encoding="utf-8") as f:
        json.dump(chair_audit, f, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, "ai_chairs_audit.json"), "w", encoding="utf-8") as f:
        json.dump(ai_audit, f, ensure_ascii=False, indent=1)
    print(f"  AI chairs: {ai_audit['chairs_placed']} of {ai_audit['chairs_total']} placed, "
          f"{ai_audit['cma_placements']} CMA/CA placements")
    for k, v in data.items():
        print(f"  {k}: {len(v['cma'])} CMA/CA rows, {len(v['er'])} ER rows")
    print(f"  chairs: {chair_audit['chairs_placed']} of {chair_audit['chairs_total']} placed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
