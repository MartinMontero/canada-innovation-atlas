"""Phase 3: region metrics for CMAs/CAs, economic regions and provinces/territories.

Reads only data/raw/ and data/processed/ (no network). Every metric is a record:
    {"value", "status", "year", "source", "is_estimated", "note"}
status is one of:
    ok         measured from a primary table/file
    estimated  imputed (is_estimated=true; the UI prefixes the value with ≈)
    na         not published for this geography (e.g. CA GDP before imputation)
    blocked    source not available yet (data/ISSUES.md), never shown as 0

Rulings applied (docs/SPEC.md §5.7/§5.8): distinct works only (F1/F2), names by
DGUID (N4), mean 2021-25 population for 5-year flows (N6), same-year
population for GDP per capita (F12), business counts are locations at CMA
level only (F11). Chain-stage inputs come from data/processed/inputs/ (stage_inputs.py,
patents.py, federal_funding.py); CMA-level VC stays BLOCKED (B4).

Usage:  .venv\\Scripts\\python -m pipeline.builders.metrics
"""
import csv
import io
import json
import os
import re
import sys
import zipfile
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RAW = os.path.join(ROOT, "data", "raw")
OUT = os.path.join(ROOT, "data", "processed", "metrics")

PROVINCE_CODES = {"10": "Newfoundland and Labrador", "11": "Prince Edward Island", "12": "Nova Scotia",
                  "13": "New Brunswick", "24": "Quebec", "35": "Ontario", "46": "Manitoba", "47": "Saskatchewan",
                  "48": "Alberta", "59": "British Columbia", "60": "Yukon", "61": "Northwest Territories",
                  "62": "Nunavut"}
BOUNDARY_CHANGE_FLAG_PCT = 2.0
# Re-audit M2: a top-10%-cited share on a handful of works is noise (North Coast ER: 63 works,
# 47.6%, ranked "strong"). Below this many distinct works the share is N/A.
MIN_WORKS_FOR_SHARE = 500  # re-check m5: 200 still let Swift Current-Moose Jaw (318 works, ±4.3 pts) rate "strong"


def m(value, status="ok", year=None, source=None, is_estimated=False, note=None):
    if value is not None and isinstance(value, float) and value != value:  # NaN guard
        raise ValueError(f"NaN metric from {source}")
    if status in ("ok", "estimated") and value is None:
        raise ValueError(f"status {status!r} with no value ({source}, {note})")
    return {"value": value, "status": status, "year": year, "source": source,
            "is_estimated": is_estimated, "note": note}


def na(source=None, note=None, year=None):
    return m(None, "na", year, source, False, note)


def blocked(note):
    return m(None, "blocked", None, None, False, note)


def rows(pid8, keep):
    z = zipfile.ZipFile(os.path.join(RAW, "statcan", f"{pid8}-eng.zip"))
    name = [n for n in z.namelist() if not n.endswith("MetaData.csv")][0]
    for r in csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig")):
        if keep(r):
            yield r


def num(r):
    return float(r["VALUE"]) if r["VALUE"] not in ("", None) else None


def strip_geo(geo):
    """'Toronto (CMA), Ontario' -> 'Toronto'; 'Ottawa - Gatineau (CMA), Ontario part, Ontario' -> 'Ottawa - Gatineau'."""
    return re.sub(r"\s*\((CMA|CA)\).*$", "", geo).strip()


# ---------------------------------------------------------------- population

def population():
    """CMA/CA population (2021 boundaries), whole units and provincial parts, by year."""
    whole, parts, names = defaultdict(dict), defaultdict(dict), {}
    for r in rows("17100148", lambda r: r["Gender"] == "Total - gender" and r["Age group"] == "All ages"):
        t, uid, v = r["DGUID"][4:9], r["DGUID"][-3:], num(r)
        if t in ("S0503", "S0504"):
            whole[uid][r["REF_DATE"]] = v
            names[uid] = {"name": strip_geo(r["GEO"]), "type": "B" if t == "S0503" else "CA", "dguid": r["DGUID"]}
        elif t in ("S0505", "S0506"):  # provincial parts of cross-border CMA/CAs; GEO ends with the province
            parts[(uid, r["GEO"])][r["REF_DATE"]] = v
    return whole, parts, names


def population_2016_boundaries():
    out = {}
    for r in rows("17100135", lambda r: r["REF_DATE"] == "2022" and r["Sex"] == "Both sexes" and r["Age group"] == "All ages"):
        if r["DGUID"][4:9] == "S0503":
            out[r["DGUID"][-3:]] = num(r)
    return out


def er_population():
    out, names = defaultdict(dict), {}
    for r in rows("17100150", lambda r: r["Gender"] == "Total - gender" and r["Age group"] == "All ages"):
        if r["DGUID"][4:9] == "S0500":
            uid = r["DGUID"][-4:]
            out[uid][r["REF_DATE"]] = num(r)
            names[uid] = r["GEO"].rsplit(",", 1)[0].strip()
    return out, names


def province_population():
    out = defaultdict(dict)
    for r in rows("17100005", lambda r: r["Gender"] == "Total - gender" and r["Age group"] == "All ages"):
        if r["DGUID"][4:9] == "A0002":
            out[r["DGUID"][-2:]][r["REF_DATE"]] = num(r)
    return out


def mean_pop(series, y0=2021, y1=2025):
    vals = [series.get(str(y)) for y in range(y0, y1 + 1)]
    return sum(vals) / len(vals) if all(v is not None for v in vals) else None


# ---------------------------------------------------------------- GDP

def gdp_2022():
    """36-10-0468-01 (millions of dollars, basic prices). CMA rows, non-CMA rows, provincial rows."""
    cma, cma_vintage, noncma, prov = {}, {}, {}, {}
    for r in rows("36100468", lambda r: r["REF_DATE"] == "2022"):
        t = r["DGUID"][4:9]
        if t == "S0503":
            cma[r["DGUID"][-3:]] = num(r)
            cma_vintage[r["DGUID"][-3:]] = r["DGUID"][:4]
        elif t == "S0505":
            # Cross-border CMA (Ottawa - Gatineau) is published only as provincial parts: sum them.
            uid = r["DGUID"][-3:]
            cma[uid] = (cma.get(uid) or 0) + num(r)
            cma_vintage[uid] = r["DGUID"][:4]
        elif r["GEO"].startswith("Non-census metropolitan areas, "):
            noncma[r["GEO"].split(", ", 1)[1]] = num(r)
        elif r["GEO"] in PROVINCE_CODES.values():
            prov[r["GEO"]] = num(r)
    # Provinces/territories with no CMA (PEI, YT, NT, NU) carry only a total: that total IS the non-CMA residual.
    for pname, v in prov.items():
        noncma.setdefault(pname, v)
    return cma, cma_vintage, noncma, prov


# ---------------------------------------------------------------- business

def business_locations():
    """33-10-1176-01, June 2026: employer business LOCATIONS (finding F11), CMA level only."""
    tot, ki = {}, defaultdict(float)
    ki_codes = ("Information and cultural industries [51]", "Professional, scientific and technical services [54]")
    for r in rows("33101176", lambda r: r["DGUID"][4:9] == "S0503" and r["Employment size"] == "Total, with employees"):
        n, uid = r["North American Industry Classification System (NAICS)"], r["DGUID"][-3:]
        if n == "Total, all industries [1]":
            tot[uid] = num(r)
        elif n in ki_codes and num(r) is not None:
            ki[uid] += num(r)
    return tot, dict(ki)


# ---------------------------------------------------------------- science

def science(level):
    fn = "cma_distinct_works_2021_2025.json" if level == "cma" else "er_distinct_works_2021_2025.json"
    d = json.load(open(os.path.join(RAW, "openalex", fn), encoding="utf-8"))
    key, coll = ("cmauid", "cmas") if level == "cma" else ("eruid", "ers")
    return {r[key]: r for r in d[coll]}, d


def science_metrics(sci_row, pop_mean, source):
    if sci_row is None:
        # N3: no geocoded research institution here: not 0, not a percentile.
        note = "no research institutions located here (OpenAlex geocodes)"
        return {"science_works_per_100k": na(source, note, "2021-2025"),
                "science_top10_share_pct": na(source, note, "2021-2025")}
    w, t = sci_row["distinct_works_2021_2025"], sci_row["distinct_top10pct_works_2021_2025"]
    cov = sci_row.get("coverage_pct")
    note = f"distinct works; top {sci_row['institutions_queried']} of {sci_row['institutions']} institutions ({cov}% of output)"
    return {
        "science_works_2021_2025": m(w, year="2021-2025", source=source, note=note),
        "science_works_per_100k": m(round(1e5 * w / pop_mean, 2) if pop_mean else None,
                                    "ok" if pop_mean else "na", "2021-2025", source,
                                    note="per 100k mean 2021-2025 population (N6)"),
        "science_top10_share_pct": (
            m(round(100 * t / w, 2), "ok", "2021-2025", source, note="share of distinct works in the global top 10% cited")
            if w >= MIN_WORKS_FOR_SHARE else
            na(source, f"fewer than {MIN_WORKS_FOR_SHARE} works 2021-2025 ({w}); a share on so few works is not reliable",
               "2021-2025")),
    }


# ---------------------------------------------------------------- stage inputs (stage_inputs.py, patents.py,
# federal_funding.py). Missing input files mean the step has not run yet: blocked, never zero.

INPUTS = os.path.join(ROOT, "data", "processed", "inputs")
MIN_PATENTS_FOR_SHARE = 20  # fractional applications 2017-2021; a retention share on fewer is not reliable


def load_input(name):
    path = os.path.join(INPUTS, name)
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else None


def stage_metrics(level, uid, cmatype, pop21, pmean, pop25, si, pat, fed):
    """Chain-stage and lens metrics for one CMA/CA or ER. si/pat/fed are the input files (or None)."""
    out = {}
    row = lambda key: (si or {}).get(key, {}).get(level, {}).get(uid)

    g = row("tricouncil_dollars")
    out["tricouncil_grants_per_capita"] = (
        m(round(g["num"] / pmean, 2), year=g["year"], source=g["source"], note=g["note"] + "; $ per person per year")
        if g and pmean else na("NSERC / SSHRC / CIHR award files", "no council payments to an institution here", "2021-22 to 2024-25"))
    c = row("research_chairs")
    out["research_chairs_per_100k"] = (
        m(round(1e5 * c["num"] / pop25, 2), year=c["year"], source=c["source"], note=c["note"] + "; per 100k, population 2025")
        if c and pop25 else na("NSERC / SSHRC / CIHR award files", "no research chair at an institution here", "2024-25"))
    out["research_chairs"] = m(c["num"], year=c["year"], source=c["source"], note=c["note"]) if c else \
        na("NSERC / SSHRC / CIHR award files", "no research chair at an institution here", "2024-25")
    a = row("ai_chairs")
    ai_src, ai_none = "CIFAR (Canada CIFAR AI Chairs roster)", "no Canada CIFAR AI Chair at a university or institute here"
    out["ai_chairs_per_100k"] = (
        m(round(1e5 * a["num"] / pop25, 2), year=a["year"], source=a["source"], note=a["note"] + "; per 100k, population 2025")
        if a and pop25 else na(ai_src, ai_none))
    out["ai_chairs"] = m(a["num"], year=a["year"], source=a["source"], note=a["note"]) if a else na(ai_src, ai_none)

    o = row("business_openings")
    out["business_opening_rate"] = (
        m(round(100 * o["num"] / o["den"], 2), year=o["year"], source=o["source"], note=o["note"]) if o else
        na("33-10-0270-01", "published for 35 of 41 CMAs; not for CAs or economic regions"))
    big = row("large_employers")
    out["large_employer_locations_per_10k"] = (
        m(round(1e4 * big["num"] / pop25, 2), year=big["year"] + " / pop 2025", source=big["source"], note=big["note"])
        if big and pop25 else na("33-10-1176-01", "CMA level only (F11)"))
    st = row("stem_workforce")
    out["stem_share_pct"] = (m(round(100 * st["num"] / st["den"], 2), year=st["year"], source=st["source"], note=st["note"])
                             if st else na("98-10-0454-01", "published for CMAs and CAs only"))
    out["bigs_beneficiaries_per_1k"] = na("33-10-0219-01", "BIGS beneficiaries are published for Canada only")
    out["high_growth_density"] = na("33-10-0143-01", "high-growth enterprises are published for Canada only (to 2013)")

    if pat is None:
        out["patents_per_100k"] = blocked("awaiting the population-weighted postal areas (F10); CIPO data is in place")
        out["ip_retention_pct"] = blocked("awaiting the population-weighted postal areas (F10)")
    else:
        p = pat.get(level, {}).get(uid)
        if p and pop21:
            out["patents_per_100k"] = m(round(1e5 * p["patents_per_year"] / pop21, 2), year=p["year"], source=p["source"],
                                        note=p["note"] + "; applications per 100k per year, population 2021")
            out["ip_retention_pct"] = (
                m(round(100 * p["retained_share"], 1), year=p["year"], source=p["source"],
                  note="Canadian-owned share: applications whose current owners include a Canadian party (CIPO "
                       "2024-10-11). It mostly reflects a Canadian applicant at filing; CIPO filings only")
                if p["patents_total"] >= MIN_PATENTS_FOR_SHARE else
                na(p["source"], f"fewer than {MIN_PATENTS_FOR_SHARE} applications {p['year']} ({p['patents_total']}); "
                                "a share on so few is not reliable", p["year"]))
            a = p.get("canadian_applicant_total") or 0
            out["ip_transferred_abroad_pct"] = (
                m(round(100 * p["transferred_share"], 1), year=p["year"], source=p["source"],
                  note="of applications with a Canadian applicant at filing, the share now owned with no Canadian party "
                       "(CIPO 2024-10-11)")
                if a >= MIN_PATENTS_FOR_SHARE else
                na(p["source"], f"fewer than {MIN_PATENTS_FOR_SHARE} applications with a Canadian applicant", p["year"]))
        else:
            out["patents_per_100k"] = na("CIPO patent data 2024-10-11", "no Canadian-inventor application placed here", "2017-2021")
            out["ip_retention_pct"] = na("CIPO patent data 2024-10-11", "no Canadian-inventor application placed here", "2017-2021")
            out["ip_transferred_abroad_pct"] = na("CIPO patent data 2024-10-11", "no Canadian-inventor application placed here", "2017-2021")

    if fed is None:
        out["federal_reach"] = blocked("awaiting the population-weighted postal areas (F10)")
        out["tech_funding_per_capita"] = blocked("awaiting the population-weighted postal areas (F10)")
    elif pop25:
        # One rule for both lenses (audit M6, qa/VERIFICATION_REPORT.md §17): Proactive Disclosure is the complete
        # register of agreements over $25k, so a place with none of a kind shows 0, stated as "no disclosed agreement",
        # whether or not it has agreements of the other kind. Never N/A for one and 0 for the other.
        f = fed.get(level, {}).get(uid) or {}
        year, source = FED_YEAR, FED_SOURCE
        note = "committed dollars (Proactive Disclosure, agreements over $25k, latest amendment), annual mean, " \
               "per person, population 2025"
        none = "0: no disclosed agreement of this kind placed here (Proactive Disclosure lists agreements over $25k); "
        reach, tech = f.get("reach_total", 0.0), f.get("tech_total", 0.0)

        def concentration(kind, total):
            """Audit M5: the largest single agreement and pass-through organisations, as shares of the total."""
            if not total:
                return ""
            top, mid = f.get(f"{kind}_top", 0.0) / total, f.get(f"{kind}_intermediary", 0.0) / total
            label = "federal_reach" if kind == "reach" else "tech_funding"
            out[f"{label}_top_agreement_pct"] = m(round(100 * top, 1), year=year, source=source,
                                                  note="largest single agreement's share of this place's total")
            out[f"{label}_intermediary_pct"] = m(round(100 * mid, 1), year=year, source=source,
                                                 note="share committed to national pass-through organisations (cluster "
                                                      "organisations, CIFAR, Mitacs, the Digital Research Alliance, CMC), "
                                                      "placed at their office")
            share = round(100 * top)  # compare the share as shown, so "over half" is never stated beside "50%"
            return (f"one agreement is {share}% of this total; " if share > 100 * DOMINANT else "")

        out["federal_reach"] = m(round(reach / pop25, 2), year=year, source=source,
                                 note=("" if reach else none) + concentration("reach", reach) + "NRC-IRAP + Strategic "
                                      "Innovation Fund + Global Innovation Clusters; " + note)
        out["federal_reach_agreements"] = m(round(f.get("reach_agreements", 0.0), 1), year=year, source=source,
                                            note="agreements weighted by recipient postal-area population share")
        out["tech_funding_per_capita"] = m(round(tech / pop25, 2), year=year, source=source,
                                           note=("" if tech else none) + concentration("tech", tech)
                                           + "AI, quantum and semiconductor agreements; " + note)
        for a in ("ai", "quantum", "semiconductors"):
            v = f.get(a, 0.0)
            out[f"tech_funding_{a}_per_capita"] = m(round(v / pop25, 2), year=year, source=source,
                                                    note=("" if v else none) + note)
    else:
        out["federal_reach"] = na(FED_SOURCE, "no 2025 population estimate for this place")
        out["tech_funding_per_capita"] = na(FED_SOURCE, "no 2025 population estimate for this place")
    return out


FED_YEAR, FED_SOURCE = "fiscal 2021-22 to 2024-25", "Proactive Disclosure G&C (commitments)"
DOMINANT = 0.5  # pipeline/builders/federal_funding.py DOMINANT


REGPAT_SOURCE = "OECD, REGPAT database, August 2026"


def regpat_metrics(level, uid, pop21, rp):
    """International patent applications per 100k (OECD REGPAT, pipeline/builders/regpat.py). rp is the input
    file or None: missing means the builder has not run (archives not registered), so blocked, never zero."""
    out = {}
    for office, label in (("pct", "PCT international applications"), ("epo", "EPO applications")):
        key = f"{office}_patents_per_100k"
        if rp is None:
            out[key] = blocked("awaiting the OECD REGPAT archives (pipeline.sources.oecd_files) and its builder")
            continue
        r = rp.get(level, {}).get(uid) or {}
        if f"{office}_per_year" in r and pop21:
            out[key] = m(round(1e5 * r[f"{office}_per_year"] / pop21, 2), year=r[f"{office}_year"], source=r["source"],
                         note=r[f"{office}_note"] + "; per 100k, population 2021")
        else:
            out[key] = na(REGPAT_SOURCE, f"no {label} with an inventor placed here",
                          "2019-2023" if office == "pct" else "2018-2022")
    return out


# ---------------------------------------------------------------- builders

def build_cmas():
    whole, parts, names = population()
    pop16 = population_2016_boundaries()
    prov_pop = province_population()
    gdp, vintage, noncma_gdp, _ = gdp_2022()
    biz, ki = business_locations()
    sci, _ = science("cma")
    si, pat, fed = load_input("stage_inputs.json"), load_input("patents.json"), load_input("federal_funding.json")
    rp = load_input("regpat.json")

    # Non-CMA population 2022 per province (2021 boundaries) for CA GDP imputation (SPEC §5.6).
    # Province of each CMA/CA comes from the boundary layer; cross-border CMAs use their published parts.
    b = json.load(open(os.path.join(ROOT, "data", "processed", "boundaries", "cma_ca_2021.geojson"), encoding="utf-8"))["features"]
    pruids = defaultdict(set)
    for f in b:
        pruids[f["properties"]["CMAUID"]].add(f["properties"]["PRUID"])
    cma_pop_by_prov = defaultdict(float)
    for uid, info in names.items():
        if info["type"] != "B":
            continue
        split = [(g, s) for (u, g), s in parts.items() if u == uid]
        if split:
            for g, s in split:
                cma_pop_by_prov[g.rsplit(", ", 1)[1]] += s.get("2022") or 0
        else:
            cma_pop_by_prov[PROVINCE_CODES[next(iter(pruids[uid]))]] += whole[uid].get("2022") or 0
    noncma_pop = {PROVINCE_CODES[p]: prov_pop[p].get("2022") - cma_pop_by_prov.get(PROVINCE_CODES[p], 0)
                  for p in PROVINCE_CODES if prov_pop[p].get("2022")}

    out = []
    for uid, info in sorted(names.items()):
        p = whole[uid]
        pop25, pop22, pmean = p.get("2025"), p.get("2022"), mean_pop(p)
        src_pop = "17-10-0148-01"
        rec = {"id": uid, "level": "cma", "cmatype": info["type"], "name": info["name"], "dguid": info["dguid"],
               "pruids": sorted(pruids.get(uid, [])), "peer_set": info["type"] == "B"}
        mt = {"population": m(pop25, year="2025", source=src_pop),
              "population_mean_2021_2025": m(round(pmean, 1) if pmean else None, "ok" if pmean else "na", "2021-2025", src_pop)}

        # GDP (Gold)
        if info["type"] == "B":
            g = gdp.get(uid)
            change = None
            if pop16.get(uid) and pop22:
                change = round(100 * (pop22 / pop16[uid] - 1), 2)
            vnote = f"GDP published on {vintage.get(uid)}-vintage CMA definition; population on 2021 boundaries"
            if change is not None:
                vnote += f" (2022 population differs by {change}% between 2016 and 2021 boundaries)"
            flagged = vintage.get(uid) != "2021" and (change is None or abs(change) > BOUNDARY_CHANGE_FLAG_PCT)
            mt["gdp_musd"] = m(g, year="2022", source="36-10-0468-01", note=vnote)
            mt["gdp_per_capita"] = m(round(1e6 * g / pop22) if g and pop22 else None, "ok" if g and pop22 else "na",
                                     "2022", "36-10-0468-01 / 17-10-0148-01", note=vnote)
            mt["gdp_boundary_flag"] = m(bool(flagged), year="2022", source="DGUID vintage vs 17-10-0135-01/0148-01",
                                        note=f"population change from boundary revision: {change}%")
        else:
            prs = sorted(pruids.get(uid, []))
            est, notes = 0.0, []
            ok = True
            for pr in prs:
                pname = PROVINCE_CODES[pr]
                part_pop = pop22 if len(prs) == 1 else next(
                    (s.get("2022") for (u, g), s in parts.items() if u == uid and g.endswith(", " + pname)), None)
                if part_pop is None or noncma_gdp.get(pname) is None or not noncma_pop.get(pname):
                    ok = False
                    break
                est += noncma_gdp[pname] * part_pop / noncma_pop[pname]
            if ok and pop22:
                mt["gdp_musd"] = m(round(est, 1), "estimated", "2022", "36-10-0468-01 non-CMA residual x population share",
                                   True, "imputed (SPEC §5.6); equals the provincial non-CMA per-capita GDP")
                mt["gdp_per_capita"] = m(round(1e6 * est / pop22), "estimated", "2022", "imputed", True,
                                         "imputed: carries no CA-specific information")
            else:
                mt["gdp_musd"] = na("36-10-0468-01", "no CA GDP; imputation inputs missing", "2022")
                mt["gdp_per_capita"] = na("36-10-0468-01", "no CA GDP", "2022")

        # Business locations (CMA only; F11). Population 2025 is the latest available for June 2026 counts.
        if info["type"] == "B" and biz.get(uid) and pop25:
            mt["business_locations_per_1k"] = m(round(1000 * biz[uid] / pop25, 2), year="2026-06 / pop 2025",
                                                source="33-10-1176-01 / 17-10-0148-01",
                                                note="employer business LOCATIONS, not firms; population year 2025 (latest)")
            mt["ki_business_locations_per_1k"] = m(round(1000 * ki.get(uid, 0) / pop25, 3), year="2026-06 / pop 2025",
                                                   source="33-10-1176-01 NAICS 51+54",
                                                   note="information/cultural + professional/scientific/technical locations")
        else:
            reason = "CAs are not published in 33-10-1176-01 (F11)" if info["type"] != "B" else "missing"
            mt["business_locations_per_1k"] = na("33-10-1176-01", reason)
            mt["ki_business_locations_per_1k"] = na("33-10-1176-01", reason)

        mt.update(science_metrics(sci.get(uid), pmean, "OpenAlex distinct works (openalex_cma.py)"))
        mt.update(stage_metrics("cma", uid, info["type"], p.get("2021"), pmean, pop25, si, pat, fed))
        mt.update(regpat_metrics("cma", uid, p.get("2021"), rp))
        mt["vc_per_capita"] = blocked("CVCA publishes provinces only (B4)")
        rec["metrics"] = mt
        out.append(rec)
    return out


def build_ers():
    pop, names = er_population()
    sci, _ = science("er")
    si, pat, fed = load_input("stage_inputs.json"), load_input("patents.json"), load_input("federal_funding.json")
    rp = load_input("regpat.json")
    out = []
    for uid, nm in sorted(names.items()):
        p = pop[uid]
        pmean = mean_pop(p)
        mt = {"population": m(p.get("2025"), year="2025", source="17-10-0150-01"),
              "population_mean_2021_2025": m(round(pmean, 1) if pmean else None, "ok" if pmean else "na",
                                             "2021-2025", "17-10-0150-01")}
        mt.update(science_metrics(sci.get(uid), pmean, "OpenAlex distinct works (openalex_cma.py)"))
        for k, why in (("business_locations_per_1k", "not published by economic region"),
                       ("ki_business_locations_per_1k", "not published by economic region")):
            mt[k] = na("33-10-1176-01", why)
        mt.update(stage_metrics("er", uid, None, p.get("2021"), pmean, p.get("2025"), si, pat, fed))
        mt.update(regpat_metrics("er", uid, p.get("2021"), rp))
        mt["vc_per_capita"] = blocked("CVCA publishes provinces only (B4)")
        out.append({"id": uid, "level": "er", "name": nm, "pruids": [uid[:2]], "peer_set": True, "metrics": mt})
    return out


def build_provinces():
    pop = province_population()
    gdp = {}
    for r in rows("36100222", lambda r: r["Prices"] == "Current prices" and r["Estimates"] == "Gross domestic product at market prices"):
        if r["DGUID"][4:9] == "A0002":
            gdp.setdefault(r["DGUID"][-2:], {})[r["REF_DATE"]] = num(r)
    gerd = {}
    for r in rows("27100359", lambda r: r["DGUID"][4:9] == "A0002"):
        gerd.setdefault(r["DGUID"][-2:], {})[r["REF_DATE"]] = num(r)
    # One common reference year for every province (latest year published for at least 10 of 13),
    # so provinces are never compared across different years.
    years = sorted({y for s in gerd.values() for y, v in s.items() if v is not None})
    gerd_year = next((y for y in reversed(years) if sum(1 for s in gerd.values() if s.get(y) is not None) >= 10), None)
    names_fr = {}
    for f in json.load(open(os.path.join(ROOT, "data", "processed", "boundaries", "pr_2021.geojson"), encoding="utf-8"))["features"]:
        p = f["properties"]
        names_fr[p["PRUID"]] = p["PRNAME"].split(" / ")[-1].strip()
    cvca = json.load(open(os.path.join(RAW, "cvca", "venture-capital-2026-q3.parsed.json"), encoding="utf-8"))
    out = []
    for pr, name in PROVINCE_CODES.items():
        cv = cvca["provinces"].get(name)
        p26 = pop[pr].get("2026")
        g = gdp.get(pr, {})
        gyear = max((y for y, v in g.items() if v is not None), default=None)
        gy = gerd_year if gerd.get(pr, {}).get(gerd_year) is not None else None
        mt = {
            "population": m(p26, year="2026", source="17-10-0005-01"),
            "gdp_musd": m(g.get(gyear), year=gyear, source="36-10-0222-01", note="expenditure-based, market prices"),
            "gerd_pct_gdp": m(gerd[pr][gy], year=gy, source="27-10-0359-01") if gy else
            na("27-10-0359-01", f"not published for {gerd_year}", gerd_year),
            "vc_musd": m(cv["total_cad_m"], year="YTD Q3 2026", source="CVCA heat map") if cv else na("CVCA"),
            "vc_deals": m(cv["deals"], year="YTD Q3 2026", source="CVCA heat map") if cv else na("CVCA"),
            "vc_per_capita": m(round(1e6 * cv["total_cad_m"] / p26, 2) if cv and p26 else None,
                               "ok" if cv and p26 else "na", "YTD Q3 2026 / pop 2026", "CVCA / 17-10-0005-01",
                               note="nine months of 2026, not annualized"),
        }
        out.append({"id": pr, "level": "pr", "name": name, "name_fr": names_fr.get(pr, name), "metrics": mt})
    return out


def main() -> int:
    os.makedirs(OUT, exist_ok=True)
    for name, data in (("cma.json", build_cmas()), ("er.json", build_ers()), ("pr.json", build_provinces())):
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1)
        print(f"  wrote data/processed/metrics/{name}: {len(data)} regions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
