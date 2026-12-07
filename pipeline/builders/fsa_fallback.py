"""Placement for postal areas with no 2021 residents (audit M1, qa/VERIFICATION_REPORT.md §17). No network.

F10 weights (fsa_weights.py) spread each forward sortation area (FSA) over CMAs and ERs by where its residents live.
An FSA with no residents gets no weight, so inventors and grant recipients there were dropped although they sit
inside one city: M5K (Toronto-Dominion Centre), M7A (Queen's Park), H4T (Saint-Laurent), and others.

Two documented fallbacks, applied only to FSAs that have no F10 weight:

  area   The FSA has a 2021 boundary polygon but no residents (H4T, L4V). It is spread over CMAs and ERs by the share of
         its polygon's area inside each.
  city   The FSA has no boundary polygon (single-building and business FSAs, which Statistics Canada does not map
         because nobody lives there). The source records give each address's city. When at least MIN_RECORDS records
         use the FSA and at least MIN_AGREE of them name the same city, that city is looked up among the 2021 census
         subdivisions (CSD) of the FSA's province in the Geographic Attribute File (92-151-X). A name that matches one
         CSD, or several in the same CMA and ER, places the FSA wholly there. Anything less stays unplaced.

The city vote uses only city names, never people's names or street addresses, and stores only counts.

Writes data/processed/fsa/fsa_fallback.json and fsa_fallback_audit.json.

Usage:  .venv\\Scripts\\python -m pipeline.builders.fsa_fallback
"""
import csv
import io
import json
import os
import re
import sys
import unicodedata
import zipfile
from collections import Counter, defaultdict

from pipeline.builders import fsa_weights

ROOT = fsa_weights.ROOT
OUT = fsa_weights.OUT
BND = fsa_weights.BND
PD = os.path.join(ROOT, "data", "raw", "open_canada", "432527ab-7aac-45b5-81d6-7597107a7013", "grants.csv")
CIPO_PARTIES = [os.path.join(ROOT, "data", "raw", "cipo", n) for n in (
    "PT_interested_party_1_to_2000000_2024-10-11.zip", "PT_interested_party_2000001_to_4000000_2024-10-11.zip")]
POSTAL = re.compile(r"^([A-Z]\d[A-Z])\s?\d[A-Z]\d$")
MIN_RECORDS, MIN_AGREE = 3, 0.8
OUTSIDE_CMA = {"", "000", "996", "997", "998", "999"}  # GAF codes for blocks outside every CMA/CA (92-151-G)
# First letter of a postal code -> 2021 province codes (Canada Post's FSA lettering).
PROVINCE = {"A": {"10"}, "B": {"12"}, "C": {"11"}, "E": {"13"}, "G": {"24"}, "H": {"24"}, "J": {"24"},
            "K": {"35"}, "L": {"35"}, "M": {"35"}, "N": {"35"}, "P": {"35"}, "R": {"46"}, "S": {"47"}, "T": {"48"},
            "V": {"59"}, "X": {"61", "62"}, "Y": {"60"}}


# Canada Post never uses D, F, I, O, Q or U in a postal code, nor W or Z as its first letter (re-audit R5).
VALID_FSA = re.compile(r"^[ABCEGHJKLMNPRSTVXY]\d[ABCEGHJKLMNPRSTVWXYZ]$")


def norm(city: str, cut_comma: bool = True) -> str:
    """'MONTRÉAL, QC' and 'Montreal' -> 'montreal'. Accents, case and punctuation are ignored. Proactive Disclosure
    often repeats the English and French city in one field ('TorontoToronto', 'Montréal Montréal'): one copy is kept.
    Census names keep their whole text (cut_comma=False): 'Sudbury, Unorganized, North Part' is not 'Sudbury'."""
    city = (city or "").split(",")[0] if cut_comma else (city or "")
    city = unicodedata.normalize("NFKD", city).encode("ascii", "ignore").decode()
    words = re.sub(r"[^a-z0-9]+", " ", city.casefold()).split()
    half = len(words) // 2
    if words and len(words) % 2 == 0 and words[:half] == words[half:]:
        words = words[:half]
    s = " ".join(words)
    if len(s) % 2 == 0 and s[: len(s) // 2] == s[len(s) // 2:]:
        s = s[: len(s) // 2]
    return s


def neighbours(weights):
    """Postal district (first two characters) -> {'cma': {uid: share}, 'er': {uid: share}} of its residents. A city
    vote must agree with the district it sits in, which rejects mistyped codes ('N5J' with city Toronto)."""
    acc = defaultdict(lambda: {"pop": 0.0, "cma": Counter(), "er": Counter()})
    for fsa, w in weights.items():
        for key in (fsa[:2], fsa[:1]):  # a district with no residents (M7, H5) falls back to its letter (M, H)
            a = acc[key]
            a["pop"] += w["pop"]
            for lvl in ("cma", "er"):
                for uid, s in w[lvl].items():
                    a[lvl][uid] += w["pop"] * s
            a["cma"][None] += w["pop"] * w["outside_cma"]
    return {p: {lvl: {k: v / a["pop"] for k, v in a[lvl].items()} for lvl in ("cma", "er")}
            for p, a in acc.items() if a["pop"]}


MIN_DISTRICT_SHARE = 0.05  # the placed CMA (or "outside") and ER must hold >= 5% of the district's residents


def record_cities():
    """FSA -> Counter of normalised city names, from CIPO inventor/owner/applicant rows and Proactive Disclosure."""
    cities = defaultdict(Counter)
    for path in CIPO_PARTIES:
        z = zipfile.ZipFile(path)
        with z.open(z.infolist()[0]) as f:
            r = csv.reader(io.TextIOWrapper(f, encoding="utf-8", newline=""), delimiter="|", quoting=csv.QUOTE_NONE)
            next(r)
            for row in r:
                if len(row) > 17 and row[17] == "CA":
                    m = POSTAL.match((row[16] or "").strip().upper())
                    if m and row[13] not in ("", "NULL"):
                        cities[m.group(1)][norm(row[13])] += 1
    csv.field_size_limit(10 ** 8)
    with open(PD, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            m = POSTAL.match((r["recipient_postal_code"] or "").strip().upper())
            if m and (r["recipient_country"] or "CA") == "CA" and r["recipient_city"]:
                cities[m.group(1)][norm(r["recipient_city"])] += 1
    return cities


def csd_places(centres: bool = False):
    """(province code, normalised CSD name) -> {(CMAUID or None, ERUID)} from the Geographic Attribute File. With
    centres, population-centre names (Alliston) are added where no CSD has the name."""
    out, pc = defaultdict(set), defaultdict(set)
    with zipfile.ZipFile(fsa_weights.GAF_ZIP) as z, z.open("2021_92-151_X.csv") as raw:
        for r in csv.DictReader(io.TextIOWrapper(raw, encoding="latin-1")):
            cma = r["CMAUID_RMRIDU"].strip()
            place = (None if cma in OUTSIDE_CMA else cma, r["ERUID_REIDU"].strip())
            pr = r["PRUID_PRIDU"].strip()
            out[(pr, norm(r["CSDNAME_SDRNOM"], cut_comma=False))].add(place)
            if centres and r["POPCTRRANAME_CTRPOPRRNOM"].strip():
                pc[(pr, norm(r["POPCTRRANAME_CTRPOPRRNOM"], cut_comma=False))].add(place)
    for k, v in pc.items():
        out.setdefault(k, v)
    return out


def by_area(fsa_geom, layers):
    """Shares of an FSA polygon's area inside each CMA and ER (equal-area enough at FSA size for shares)."""
    out = {"cma": {}, "er": {}}
    for lvl, (geoms, ids, tree) in layers.items():
        for k in tree.query(fsa_geom):
            part = geoms[k].intersection(fsa_geom).area
            if part > 0:
                out[lvl][ids[k]] = out[lvl].get(ids[k], 0.0) + part / fsa_geom.area
    return out


def polygons(name, key):
    from shapely.geometry import shape
    from shapely.strtree import STRtree
    feats = json.load(open(os.path.join(BND, name), encoding="utf-8"))["features"]
    geoms = [shape(f["geometry"]) for f in feats]
    return geoms, [f["properties"][key] for f in feats], STRtree(geoms)


def build(weights=None, cities=None, places=None):
    weights = weights if weights is not None else json.load(open(os.path.join(OUT, "fsa_weights.json"), encoding="utf-8"))
    cities = cities if cities is not None else record_cities()
    places = places if places is not None else csd_places()
    fsa_geoms, fsa_ids, _ = polygons("fsa_2021.geojson", "CFSAUID")
    poly = dict(zip(fsa_ids, fsa_geoms))
    layers = {"cma": polygons("cma_ca_2021.geojson", "CMAUID"), "er": polygons("er_2021.geojson", "ERUID")}
    district = neighbours(weights)
    out, audit = {}, {"area": [], "city": [], "unplaced": []}
    for fsa in sorted(set(cities) | (set(poly) - set(weights))):
        if fsa in weights:
            continue
        votes = cities.get(fsa, Counter())
        n = sum(votes.values())
        if fsa in poly:
            s = by_area(poly[fsa], layers)
            out[fsa] = {"cma": {k: round(v, 6) for k, v in s["cma"].items()},
                        "er": {k: round(v, 6) for k, v in s["er"].items()},
                        "outside_cma": round(max(0.0, 1 - sum(s["cma"].values())), 6), "basis": "area"}
            audit["area"].append({"fsa": fsa, "records": n})
            continue
        d = district.get(fsa[:2]) or district.get(fsa[:1])
        lives = lambda p: bool(d) and d["cma"].get(p[0], 0) >= MIN_DISTRICT_SHARE and d["er"].get(p[1], 0) >= MIN_DISTRICT_SHARE
        # Each record votes for the place its city resolves to, so Dorval and Montréal agree on one CMA and ER (R6).
        # A name shared by several subdivisions keeps only those where the district's residents live (R5).
        placed, cities_by_place = Counter(), defaultdict(Counter)
        for city, k in votes.items():
            match = set().union(*(places.get((pr, city), set()) for pr in PROVINCE.get(fsa[0], ())))
            if len(match) > 1:
                match = {p for p in match if lives(p)}
            if len(match) == 1:
                p = next(iter(match))
                placed[p] += k
                cities_by_place[p][city] += k
        (place, top) = placed.most_common(1)[0] if placed else (None, 0)
        reason = None
        if not VALID_FSA.match(fsa):
            reason = "not a valid postal code (letters Canada Post does not use)"
        elif n < MIN_RECORDS:
            reason = f"fewer than {MIN_RECORDS} records"
        elif place is None:
            reason = "no city on the records matches one census subdivision"
        elif top / n < MIN_AGREE:
            reason = f"no single place named by {int(MIN_AGREE * 100)}% of records"
        elif not lives(place):
            reason = "city is not where the postal district's residents live (likely a mistyped code)"
        if reason:
            audit["unplaced"].append({"fsa": fsa, "records": n, "reason": reason})
            continue
        cma, er = place
        city = cities_by_place[place].most_common(1)[0][0]
        out[fsa] = {"cma": {cma: 1.0} if cma else {}, "er": {er: 1.0}, "outside_cma": 0.0 if cma else 1.0,
                    "basis": "city", "city": city, "agree": round(top / n, 3)}
        audit["city"].append({"fsa": fsa, "records": n, "city": city, "agree": round(top / n, 3)})
    return out, audit


def main() -> int:
    if not fsa_weights.gaf_present():
        print("fsa_fallback: the Geographic Attribute File is not registered; no fallback written")
        return 0
    out, audit = build()
    with open(os.path.join(OUT, "fsa_fallback.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, sort_keys=True)
    with open(os.path.join(OUT, "fsa_fallback_audit.json"), "w", encoding="utf-8") as f:
        json.dump(audit, f, indent=1)
    print(f"fsa_fallback: {len(audit['area'])} by area, {len(audit['city'])} by city, {len(audit['unplaced'])} unplaced")
    return 0


def placement_weights():
    """F10 weights plus the fallback for FSAs with no residents. Returns (weights, set of fallback FSAs)."""
    w = json.load(open(os.path.join(OUT, "fsa_weights.json"), encoding="utf-8"))
    path = os.path.join(OUT, "fsa_fallback.json")
    fb = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    return {**fb, **w}, set(fb) - set(w)


if __name__ == "__main__":
    sys.exit(main())
