"""Distinct OpenAlex works per CMA/CA, 2021-2025 (Phase 2 fix for findings F1/F2).

Summing per-institution lineage counts is wrong for CMA scores: lineage rolls
umbrella records (Gouvernement du Québec, Université du Québec, Government of
Canada) up to a single geocode, and co-authored works are counted once per
institution. This script asks OpenAlex for the number of DISTINCT works with at
least one author directly affiliated (authorships.institutions.id) with an
institution located in each CMA/CA.

Method
  * Institution -> CMA/CA: point-in-polygon of the OpenAlex geocode against the
    repaired 2021 CMA/CA layer (data/processed/boundaries/cma_ca_2021.geojson).
  * Government bodies (Phase 2 finding N1, one uniform rule): a government-typed
    institution is jurisdiction-wide, and not attributed to any CMA/CA or ER,
    when it is a jurisdiction root ("Government of X", "Gouvernement du Québec")
    or is geocoded inside a capital's CMA/CA. Their works are reported as
    government science totals instead.
  * Umbrella exclusion (non-government): an institution's own works are
    excluded when less than half of its children's output is in its own CMA
    AND it is non-academic or a network whose children out-publish it (e.g.
    Université du Québec, province-wide health networks).
  * The same members and exclusions produce a second file for the 76 economic
    regions (Phase 2 finding N2), using the repaired ER layer.
  * OpenAlex OR filters take at most 100 ids, so each CMA uses its top 100
    institutions by own 2021-25 output; coverage_pct records the share of the
    CMA's institutional output those 100 represent (>= 96.7% everywhere).
    Counts are therefore lower bounds for the 10 largest CMAs.

Usage:  .venv\\Scripts\\python -m pipeline.sources.openalex_cma
"""
import json
import re
import os
import sys
import urllib.parse

from shapely.geometry import Point, shape
from shapely.strtree import STRtree

from pipeline.sources.fetch import ROOT, now_iso
from pipeline.sources.science_grants import OA, oa_count, openalex_key, save_json, works_2021_2025

ACADEMIC = {"education"}
OR_LIMIT = 100
TOP10 = ",citation_normalized_percentile.is_in_top_10_percent:true"
YEARS = "publication_year:2021-2025"


def short(i):
    return i["id"].rsplit("/", 1)[-1]


def assign_cmas(inst):
    path = os.path.join(ROOT, "data", "processed", "boundaries", "cma_ca_2021.geojson")
    feats = json.load(open(path, encoding="utf-8"))["features"]
    geoms = [shape(f["geometry"]) for f in feats]
    tree = STRtree(geoms)
    names = {}
    for f in feats:
        p = f["properties"]
        names.setdefault(p["CMAUID"], {"name": p["CMANAME"], "type": p["CMATYPE"], "pruids": set()})
        names[p["CMAUID"]]["pruids"].add(p["PRUID"])
    out = {}
    for i in inst:
        g = i.get("geo") or {}
        if g.get("latitude") is None:
            out[short(i)] = None
            continue
        pt = Point(g["longitude"], g["latitude"])
        hits = sorted({feats[k]["properties"]["CMAUID"] for k in tree.query(pt) if geoms[k].covers(pt)})
        out[short(i)] = hits[0] if hits else None
    return out, names


# Provincial, territorial and national capitals (CMA/CA names in the 2021 boundary file).
# Iqaluit is not a CMA/CA, so its government bodies already fall outside every CMA/CA.
CAPITALS = ["Ottawa - Gatineau", "Québec", "Toronto", "Victoria", "Edmonton", "Regina", "Winnipeg", "Halifax",
            "Fredericton", "St. John's", "Charlottetown", "Whitehorse", "Yellowknife"]
GOV_ROOT = re.compile(r"^(Government of|Gouvernement du|Gouvernement de la)\b", re.I)


def base_name(s):
    s = re.sub(r"\s*\([^)]*part[^)]*\)\s*$", "", s or "", flags=re.I)
    return " ".join(s.replace("–", "-").split()).lower()


def government_excluded(by_id, cma, names):
    """Phase 2 finding N1: one rule for every government body.

    A government-typed institution is treated as jurisdiction-wide (its works are
    not attributed to any CMA/CA or ER) when it is a jurisdiction root
    ("Government of X") or is geocoded inside a capital's CMA/CA, where federal
    and provincial departments are headquartered. Government bodies elsewhere
    (e.g. the Canadian Space Agency in Longueuil) keep their location.
    """
    capital_uids = {uid for uid, v in names.items() if base_name(v["name"]) in {base_name(c) for c in CAPITALS}}
    missing = {base_name(c) for c in CAPITALS} - {base_name(names[u]["name"]) for u in capital_uids}
    if missing:
        raise RuntimeError(f"capital CMA/CAs not found: {sorted(missing)}")
    out = {}
    for iid, i in by_id.items():
        if i.get("type") != "government":
            continue
        root = bool(GOV_ROOT.match(i.get("display_name") or ""))
        if root or cma[iid] in capital_uids:
            out[iid] = {"display_name": i["display_name"], "own_works_2021_2025": works_2021_2025(i),
                        "geocoded_cmauid": cma[iid],
                        "reason": "jurisdiction root" if root else "government body geocoded in a capital"}
    return out


def assign_ers(inst):
    path = os.path.join(ROOT, "data", "processed", "boundaries", "er_2021.geojson")
    feats = json.load(open(path, encoding="utf-8"))["features"]
    geoms = [shape(f["geometry"]) for f in feats]
    tree = STRtree(geoms)
    names = {f["properties"]["ERUID"]: {"name": f["properties"]["ERNAME"], "pruid": f["properties"]["PRUID"]} for f in feats}
    out = {}
    for i in inst:
        g = i.get("geo") or {}
        if g.get("latitude") is None:
            out[short(i)] = None
            continue
        pt = Point(g["longitude"], g["latitude"])
        hits = sorted({feats[k]["properties"]["ERUID"] for k in tree.query(pt) if geoms[k].covers(pt)})
        out[short(i)] = hits[0] if hits else None
    return out, names


# Places that are not a city: OpenAlex geocodes such records to a province/country centroid
# (re-audit M3: Amii, Edmonton, sat at Alberta's centroid in the Banff-Jasper ER). "Québec" is
# deliberately absent: it is the city's name.
NOT_A_CITY = {"Alberta", "British Columbia", "Manitoba", "New Brunswick", "Newfoundland and Labrador",
              "Nova Scotia", "Ontario", "Prince Edward Island", "Quebec", "Saskatchewan", "Yukon",
              "Northwest Territories", "Nunavut", "Canada"}


def unlocated(by_id):
    """Institutions whose OpenAlex location is a province, territory or country, not a city."""
    out = {}
    for iid, i in by_id.items():
        city = ((i.get("geo") or {}).get("city") or "").strip()
        if not city or city in NOT_A_CITY:
            out[iid] = {"display_name": i["display_name"], "type": i.get("type"), "geo_city": city or None,
                        "own_works_2021_2025": works_2021_2025(i),
                        "reason": "located only to a province, territory or country centroid"}
    return out


def umbrellas(by_id, cma):
    """Academic and other non-government networks (government bodies: government_excluded)."""
    found = {}
    for iid, i in by_id.items():
        if i.get("type") == "government":
            continue
        kids = [short(a) for a in i.get("associated_institutions", [])
                if a.get("relationship") == "child" and short(a) in by_id]
        if not kids:
            continue
        kid_works = sum(works_2021_2025(by_id[k]) for k in kids)
        if not kid_works:
            continue
        local = sum(works_2021_2025(by_id[k]) for k in kids if cma[k] == cma[iid]) / kid_works
        own = works_2021_2025(i)
        if local < 0.5 and (i.get("type") not in ACADEMIC or own < kid_works):
            found[iid] = {"display_name": i["display_name"], "type": i.get("type"), "own_works_2021_2025": own,
                          "children": len(kids), "children_share_in_own_cma": round(local, 3),
                          "geocoded_cmauid": cma[iid]}
    return found


def main() -> int:
    inst = json.load(open(os.path.join(ROOT, "data", "raw", "openalex", "institutions_ca.json"), encoding="utf-8"))
    by_id = {short(i): i for i in inst}
    cma, names = assign_cmas(inst)
    umb = umbrellas(by_id, cma)
    gov = government_excluded(by_id, cma, names)
    unloc = unlocated(by_id)
    excluded = set(umb) | set(gov) | set(unloc)
    er, er_names = assign_ers(inst)

    key = openalex_key()
    headers = {"Authorization": f"Bearer {key}"} if key else {}

    def run(assign, label_of, keyname):
        members = {}
        for iid, c in assign.items():
            if c and iid not in excluded and works_2021_2025(by_id[iid]) > 0:
                members.setdefault(c, []).append(iid)
        rows = []
        for c, ids in sorted(members.items()):
            ids.sort(key=lambda k: -works_2021_2025(by_id[k]))
            chosen = ids[:OR_LIMIT]
            total_own = sum(works_2021_2025(by_id[k]) for k in ids)
            covered = sum(works_2021_2025(by_id[k]) for k in chosen)
            flt = f"authorships.institutions.id:{'|'.join(chosen)},{YEARS}"
            works = oa_count(flt, headers)
            top = oa_count(flt + TOP10, headers)
            row = {keyname: c, **label_of(c), "institutions": len(ids), "institutions_queried": len(chosen),
                   "coverage_pct": round(100 * covered / total_own, 2) if total_own else None,
                   "distinct_works_2021_2025": works, "distinct_top10pct_works_2021_2025": top,
                   "queried_ids": chosen}
            rows.append(row)
            print(f"  {keyname} {c} {row['name'][:36]:36s} works={works:7d} top10={top:6d} cov={row['coverage_pct']}%")
        return rows

    common = {
        "method": __doc__.split("Usage:")[0].strip(),
        "generated_at": now_iso(),
        "umbrellas_excluded": umb,
        "government_excluded": gov,
        "government_excluded_total_works_2021_2025": sum(v["own_works_2021_2025"] for v in gov.values()),
        "unlocated_excluded": unloc,
    }
    cma_rows = run(cma, lambda c: {"name": names[c]["name"], "cmatype": names[c]["type"],
                                   "pruids": sorted(names[c]["pruids"])}, "cmauid")
    outside = [iid for iid, c in cma.items() if not c and iid not in excluded and works_2021_2025(by_id[iid]) > 0]
    save_json("openalex/cma_distinct_works_2021_2025.json", dict(common, cmas=cma_rows, institutions_outside_cma_ca={
        "count": len(outside), "own_works_2021_2025": sum(works_2021_2025(by_id[k]) for k in outside)}),
        source="OpenAlex", url=f"{OA}/works?filter=authorships.institutions.id:...,{YEARS}", data_year="2021-2025",
        notes=f"distinct works per CMA/CA for {len(cma_rows)} CMA/CAs; {len(umb)} umbrella and {len(gov)} government records excluded")

    er_rows = run(er, lambda e: {"name": er_names[e]["name"], "pruid": er_names[e]["pruid"]}, "eruid")
    save_json("openalex/er_distinct_works_2021_2025.json", dict(common, ers=er_rows),
              source="OpenAlex", url=f"{OA}/works?filter=authorships.institutions.id:...,{YEARS}", data_year="2021-2025",
              notes=f"distinct works per economic region for {len(er_rows)} ERs (Phase 2 finding N2)")
    print(f"OpenAlex distinct works: {len(cma_rows)} CMA/CAs, {len(er_rows)} ERs; excluded {len(umb)} umbrella "
          f"and {len(gov)} government records ({common['government_excluded_total_works_2021_2025']} works)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
