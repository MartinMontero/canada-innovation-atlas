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
  * Umbrella exclusion: an institution's own works are excluded when less than
    half of its children's output is in its own CMA AND it is non-academic or a
    network whose children out-publish it (e.g. Université du Québec, federal
    departments that book regional labs to an Ottawa HQ). Excluded records and
    their works are listed in the output.
  * OpenAlex OR filters take at most 100 ids, so each CMA uses its top 100
    institutions by own 2021-25 output; coverage_pct records the share of the
    CMA's institutional output those 100 represent (>= 96.7% everywhere).
    Counts are therefore lower bounds for the 10 largest CMAs.

Usage:  .venv\\Scripts\\python -m pipeline.sources.openalex_cma
"""
import json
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


def umbrellas(by_id, cma):
    found = {}
    for iid, i in by_id.items():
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

    members = {}
    for iid, c in cma.items():
        if c and iid not in umb and works_2021_2025(by_id[iid]) > 0:
            members.setdefault(c, []).append(iid)

    key = openalex_key()
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    rows = []
    for c, ids in sorted(members.items()):
        ids.sort(key=lambda k: -works_2021_2025(by_id[k]))
        chosen = ids[:OR_LIMIT]
        total_own = sum(works_2021_2025(by_id[k]) for k in ids)
        covered = sum(works_2021_2025(by_id[k]) for k in chosen)
        flt = f"authorships.institutions.id:{'|'.join(chosen)},{YEARS}"
        works = oa_count(flt, headers)
        top = oa_count(flt + TOP10, headers)
        rows.append({
            "cmauid": c, "name": names[c]["name"], "cmatype": names[c]["type"],
            "pruids": sorted(names[c]["pruids"]),
            "institutions": len(ids), "institutions_queried": len(chosen),
            "coverage_pct": round(100 * covered / total_own, 2) if total_own else None,
            "distinct_works_2021_2025": works, "distinct_top10pct_works_2021_2025": top,
            "queried_ids": chosen,
        })
        print(f"  {names[c]['name'][:40]:40s} works={works:7d} top10={top:6d} cov={rows[-1]['coverage_pct']}%")

    outside = [iid for iid, c in cma.items() if not c and works_2021_2025(by_id[iid]) > 0]
    save_json("openalex/cma_distinct_works_2021_2025.json", {
        "method": __doc__.split("Usage:")[0].strip(),
        "generated_at": now_iso(),
        "cmas": rows,
        "umbrellas_excluded": umb,
        "institutions_outside_cma_ca": {"count": len(outside),
                                         "own_works_2021_2025": sum(works_2021_2025(by_id[k]) for k in outside)},
    }, source="OpenAlex", url=f"{OA}/works?filter=authorships.institutions.id:...,{YEARS}",
        data_year="2021-2025",
        notes=f"distinct works per CMA/CA for {len(rows)} CMA/CAs; {len(umb)} umbrella records excluded")
    print(f"OpenAlex CMA distinct works: {len(rows)} CMA/CAs, {len(umb)} umbrellas excluded, "
          f"{len(outside)} institutions outside any CMA/CA")
    return 0


if __name__ == "__main__":
    sys.exit(main())
