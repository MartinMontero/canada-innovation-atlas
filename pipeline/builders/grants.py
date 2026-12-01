"""Tri-agency grants: institution -> OpenAlex -> CMA/ER crosswalk and its audit (SPEC F5, F6, F7).

Reads the council award files already in data/raw/open_canada (no network) and writes:
  data/processed/grants/crosswalk.json  one row per (council, payee institution): dollars, OpenAlex match,
                                        match method, CMA/CA and ER of the matched institution
  data/processed/grants/audit.json      per council: dollars by outcome, match rate, the F5 verdict and the
                                        largest unmatched payees (reported, never dropped silently)

Rules from docs/SPEC.md:
  F5  payee institution -> OpenAlex institution -> CMA polygon; every match method recorded; >= 98% of
      dollars per council matched before any display; unmatched dollars reported.
  F6  annual payments only: NSERC "AwardAmount" and SSHRC "Amount" per fiscal-year file, CIHR
      "AmountPaidFY" (amount paid in that fiscal year); never multi-year totals.
  F7  tri-agency programmes administered by SSHRC (TIPS: Research Support Fund, CFREF, CRC, NFRF, CBRF,
      CERC) are a separate "TIPS" council, not SSHRC research grants; common window fiscal 2021-22 to
      2024-25 for every council.

Nothing here is displayed: the federal reach layer stays hidden in layers.json until F5 and F10 pass an audit.
Only institution-level totals are stored, never the names of individual award holders.

Approach adapted from canciv (github.com/suhailkhalid/canciv, MIT; a port of Andrej Karpathy's usaciv,
MIT): fold names to accent-free lower case, split out SSHRC's TIPS programmes, and keep a small hand
crosswalk for council spellings that do not fold to a reference name. Differences here: the reference is
OpenAlex (as F5 requires) rather than Wikidata, four fiscal years rather than the latest one, each file is
decoded by its real character set (several are Windows-1252, see docs/PRESERVATION.md) instead of UTF-8
with replacement characters, and every match carries its method.

Usage:  .venv\\Scripts\\python -m pipeline.builders.grants
"""
import csv
import io
import json
import os
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OC = os.path.join(ROOT, "data", "raw", "open_canada")
OUT = os.path.join(ROOT, "data", "processed", "grants")
NSERC_DIR = os.path.join(OC, "c1b0f627-8c29-427c-ab73-33968ad9176e")
SSHRC_DIR = os.path.join(OC, "b4e2b302-9bc6-4b33-b880-6496f8cef0f1")
CIHR_DIR = os.path.join(OC, "49edb1d7-5cb4-4fa7-897c-515d1aad5da3")
WINDOW = (2021, 2022, 2023, 2024)  # fiscal 2021-22 .. 2024-25 (F7 common window)
F5_THRESHOLD = 0.98

# SSHRC award-file programmes that are tri-agency (TIPS), after canciv's TIPS_PROGRAMS list.
TIPS_PROGRAMS = ("Research Support Fund", "New Frontiers in Research Fund", "Parental Leave - NFRF",
                 "Canada Biomedical Research Fund", "Canada Research Chairs", "Canada First Research Excellence Fund",
                 "Canada Excellence Research Chair", "Canada 150 Research Chair")

# Council spellings that do not fold to an OpenAlex name -> OpenAlex institution id. Each was checked against
# data/raw/openalex/institutions_ca.json (display name in the comment). Western, Ontario Tech, Saint Mary's
# and TÉLUQ spellings follow canciv's CROSSWALK; the rest were added from this build's unmatched list.
HAND = {
    "laurentian university of sudbury": "I52353378",                       # Laurentian University
    "lambton college of applied arts and technology": "I2802970429",       # Lambton College
    "red river college polytechnic": "I201164356",                         # Red River College
    "niagara college canada": "I112532030",                                # Niagara College
    "sir sandford fleming college of applied arts and technology": "I14232583",  # Fleming College
    "sheridan institute of technology and advanced learning": "I89455037",  # Sheridan College
    "college la cite": "I3131862621",                                      # La Cité Collégiale
    "georgian college of applied arts and technology": "I213289150",       # Georgian College
    "fanshawe college of applied arts and technology": "I188385375",       # Fanshawe College
    "university of western ontario": "I125749732",                         # Western University
    "university of ontario institute of technology": "I39470171",          # Ontario Tech University
    "saint mary s university halifax": "I66890659",                        # Saint Mary's University
    "tele universite": "I200745827",                                       # Université TÉLUQ
    "emily carr university of art design": "I309607013",                   # Emily Carr University of Art and Design
    "nova scotia college of art and design university": "I45280688",       # NSCAD University
    "grant macewan university": "I924318406",                              # MacEwan University
    "king s university college at western university": "I4405252684",      # King's University College
    "the king s university edmonton": "I61614213",                         # The King's University
    "king s university edmonton": "I61614213",
    "george brown college of applied arts and technology": "I20516417",    # George Brown College
    "humber college institute of technology and advanced learning": "I181942792",  # Humber Polytechnic
    "conestoga college institute of technology and advanced learning": "I108245028",  # Conestoga College
    "st clair college of applied arts and technology": "I2799316669",      # St. Clair College
    "algonquin college of applied arts and technology": "I103893186",      # Algonquin College
    "algoma university college": "I86519414",                              # Algoma University
    "cambrian college of applied arts and technology": "I159347150",       # Cambrian College
    "st lawrence college of applied arts and technology": "I894213108",    # St. Lawrence College
    "teluq": "I200745827",                                                 # Université TÉLUQ
    "ctr for commercial of regenerative med": "I4405292228",               # Centre for Commercialization of Regenerative Medicine
    "youth science foundation canada": "I4210136662",                      # Youth Science Canada (renamed)
    "institute for research in immunology and cancer cecr in therapeutics discovery": "I4210096154",  # IRIC
    "institute for research in immun and cancer cecr in therapeutics discovery": "I4210096154",
    # CIHR payees: research arms of hospitals, named by their health network (same site, same CMA).
    "ciusss de centre ouest de l ile de montreal jewish general": "I2801824472",  # Jewish General Hospital
    "ciusss de l ouest de l ile de montreal douglas hospital": "I2799434747",     # Douglas Mental Health University Institute
    "ciusss est de l ile de montreal maisonneuve rosemont": "I29045822",          # Hôpital Maisonneuve-Rosemont
    "children s hospital of eastern ontario research institute inc": "I4405281103",  # CHEO Research Institute
    "london health sciences centre res inc": "I4405256865",              # London Health Sciences Centre Research Institute
    "institute for clinical evaluative sciences toronto": "I4210147079",  # Institute for Clinical Evaluative Sciences
    "toronto east health network michael garron hospital": "I2802213372",  # Toronto East General Hospital (Michael Garron)
    "humber river health": "I2802752716",                                # Humber River Regional Hospital
    "royal college of physicians and surgeons": "I92389990",             # Royal College of Physicians and Surgeons of Canada
    "inst de rech robert sauve en sante et en securite du travail": "I14044430",  # IRSST
    "nscad university nova scotia college of art and design": "I45280688",  # NSCAD University
}


def fold(s):
    """Accent-free lower case, punctuation to spaces, single spaces (after canciv's fold)."""
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = s.replace("&", " and ").replace("’", "'").replace("+", " ")
    return " ".join("".join(c if c.isalnum() else " " for c in s).split())


def read_text(path):
    """Decode by the file's real character set: UTF-8 when it is valid UTF-8, else Windows-1252."""
    raw = open(path, "rb").read()
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252")


def money(text):
    try:
        return float(text) if text not in (None, "") else 0.0
    except ValueError:
        return 0.0


def clean(name):
    return " ".join((name or "").split())


# ------------------------------------------------------------------ council files

def nserc():
    """{(name, where): dollars}; where is 'canada' or 'outside'."""
    out = defaultdict(float)
    for y in WINDOW:
        rows = csv.DictReader(io.StringIO(read_text(os.path.join(NSERC_DIR, f"NSERC_FY{y}_Expenditures.csv"))))
        for r in rows:
            where = "canada" if (r.get("CountryEN") or "").upper() in ("CANADA", "") else "outside"
            out[(clean(r.get("Institution-Établissement")), where)] += money(r.get("AwardAmount"))
    return out


def sshrc():
    """SSHRC research grants and the TIPS programmes from the same files, kept apart (F7)."""
    own, tips = defaultdict(float), defaultdict(float)
    for y in WINDOW:
        name = next(f for f in os.listdir(SSHRC_DIR) if f"_FY{y}_" in f and "Expenditures" in f)
        for r in csv.DictReader(io.StringIO(read_text(os.path.join(SSHRC_DIR, name)))):
            where = "outside" if (r.get("Province_EN") or "") == "Outside of Canada" else "canada"
            target = tips if (r.get("Program") or "").startswith(TIPS_PROGRAMS) else own
            target[(clean(r.get("Institution")), where)] += money(r.get("Amount-Montant"))
    return own, tips


XL = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def xlsx_rows(path):
    """Rows of the first worksheet as lists of strings (standard library only; streams the sheet)."""
    with zipfile.ZipFile(path) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            shared = ["".join(t.text or "" for t in si.iter(XL + "t"))
                      for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(XL + "si")]
        with z.open("xl/worksheets/sheet1.xml") as f:
            for _, el in ET.iterparse(f):
                if el.tag != XL + "row":
                    continue
                row = {}
                for c in el.iter(XL + "c"):
                    col = re.match(r"[A-Z]+", c.get("r")).group(0)
                    v = c.find(XL + "v")
                    if c.get("t") == "s" and v is not None:
                        row[col] = shared[int(v.text)]
                    elif c.get("t") == "inlineStr":
                        row[col] = "".join(t.text or "" for t in c.iter(XL + "t"))
                    else:
                        row[col] = v.text if v is not None else ""
                yield row
                el.clear()


CIHR_PLACE = re.compile(r"\s*\(([^()]*),\s*([^()]*)\)\s*$")   # "(Burnaby, B.C.)"
CIHR_ONE_PLACE = re.compile(r"\s*\(([^(),]*)\)\s*$")               # "(Toronto)", "(QC)", "(Ont.)"


def cihr():
    out = defaultdict(float)
    for y in WINDOW:
        path = os.path.join(CIHR_DIR, f"cihr_investments_investissements_irsc_{y}{(y + 1) % 100:02d}.xlsx")
        header = None
        for row in xlsx_rows(path):
            if header is None:
                header = {v: k for k, v in row.items()}
                continue
            en = row.get(header["InstitutionPaidNameEN_NomEtablissementPayeAN"], "")
            fr = row.get(header["InstitutionPaidNameFR_NomEtablissementPayeFR"], "")
            name = clean(en or fr)
            # CIHR names payments abroad explicitly ("Direct payment to individual outside Canada"); every
            # other payee is Canadian. A trailing "(City, Province)" or "(City)" is dropped before matching.
            where = "outside" if "outside canada" in fold(name) else "canada"
            m = CIHR_PLACE.search(name) or CIHR_ONE_PLACE.search(name)
            if m:
                name = name[:m.start()].strip()
            out[(name, where)] += money(row.get(header["AmountPaidFY_MontantPayeAF"]))
    return out


# ------------------------------------------------------------------ matching

def reference():
    inst = json.load(open(os.path.join(ROOT, "data", "raw", "openalex", "institutions_ca.json"), encoding="utf-8"))
    by_id = {i["id"].rsplit("/", 1)[-1]: i for i in inst}
    index = defaultdict(set)
    for iid, i in by_id.items():
        for n in [i["display_name"]] + list(i.get("display_name_alternatives") or []):
            index[fold(n)].add(iid)
            index[fold(re.sub(r"^the\s+", "", n, flags=re.I))].add(iid)
    return by_id, index


def match(name, by_id, index):
    """(openalex id, method) or (None, reason). Methods: exact, variant, hand."""
    f = fold(name)
    if not name or f == "grantee" or f.startswith("direct payment to individual"):
        return None, "no institution named"
    candidates = [("exact", name)]
    m = re.match(r"^(.*?)\s*\((.*)\)\s*$", name)
    if m:  # "Western University (The University of Western Ontario)": try each side
        candidates += [("variant", m.group(1)), ("variant", m.group(2))]
    candidates.append(("variant", re.sub(r"\s+-\s+.*$", "", name)))  # "Saint Mary's University - Halifax"
    for method, cand in candidates:
        for c in (cand, re.sub(r"^the\s+", "", cand, flags=re.I)):
            ids = index.get(fold(c))
            if not ids:
                continue
            if len(ids) == 1:
                return next(iter(ids)), method
            # Same name for several records: only the payee's own wording may pick one (its city), never a guess.
            by_city = [k for k in ids if (fold((by_id[k].get("geo") or {}).get("city")) or "#") in f]
            if len(by_city) == 1:
                return by_city[0], method + " (city in name)"
            return None, "ambiguous name"
    for cand in [name] + ([m.group(1), m.group(2)] if m else []):
        hit = HAND.get(fold(cand))
        if hit:
            return hit, "hand"
    return None, "no OpenAlex match"


def build():
    from pipeline.sources.openalex_cma import assign_cmas, assign_ers, unlocated
    by_id, index = reference()
    stale = {k: v for k, v in HAND.items() if v not in by_id}
    if stale:
        raise RuntimeError(f"hand crosswalk points at unknown OpenAlex ids: {stale}")
    inst = list(by_id.values())
    cma, cma_names = assign_cmas(inst)
    er, er_names = assign_ers(inst)
    centroid = unlocated(by_id)

    own, tips = sshrc()
    councils = {"NSERC": nserc(), "SSHRC": own, "TIPS": tips, "CIHR": cihr()}
    rows, audit = [], {}
    for council, totals in councils.items():
        acc = defaultdict(float)
        unmatched = []
        for (name, where), dollars in totals.items():
            if dollars == 0:
                continue
            row = {"council": council, "payee": name, "dollars": round(dollars, 2), "where": where}
            if where == "outside":
                row.update({"outcome": "outside Canada"})
            else:
                iid, method = match(name, by_id, index)
                if iid is None:
                    row.update({"outcome": method})
                    if method in ("no OpenAlex match", "ambiguous name"):
                        unmatched.append((dollars, name))
                else:
                    located = iid not in centroid
                    row.update({"openalex_id": iid, "openalex_name": by_id[iid]["display_name"], "method": method,
                                "cmauid": cma.get(iid) if located else None, "eruid": er.get(iid) if located else None,
                                "outcome": "placed" if located else "matched, located only to a province"})
            acc[row["outcome"]] += dollars
            rows.append(row)
        total = sum(acc.values())
        named_canada = total - acc["outside Canada"] - acc["no institution named"]
        matched = acc["placed"] + acc["matched, located only to a province"]
        rate = matched / named_canada if named_canada else 0.0
        methods = defaultdict(float)
        for r in rows:
            if r["council"] == council and r.get("method"):
                methods[r["method"].split(" (")[0]] += r["dollars"]
        audit[council] = {
            "fiscal_years": [f"{y}-{(y + 1) % 100:02d}" for y in WINDOW],
            "dollars_total": round(total, 2),
            "dollars_by_outcome": {k: round(v, 2) for k, v in sorted(acc.items())},
            "dollars_by_method": {k: round(v, 2) for k, v in sorted(methods.items())},
            "dollars_named_canadian_payee": round(named_canada, 2),
            "match_rate_named_canadian": round(rate, 4),
            "match_rate_all_dollars": round(matched / total, 4) if total else 0.0,
            "dollars_in_a_cma_ca": round(sum(r["dollars"] for r in rows if r["council"] == council and r.get("cmauid")), 2),
            "f5_threshold": F5_THRESHOLD,
            "f5_pass": rate >= F5_THRESHOLD,
            "largest_unmatched": [{"payee": n, "dollars": round(v, 2)} for v, n in sorted(unmatched, reverse=True)[:25]],
        }
    return rows, audit


def main() -> int:
    rows, audit = build()
    os.makedirs(OUT, exist_ok=True)
    rows.sort(key=lambda r: (r["council"], -r["dollars"]))
    with open(os.path.join(OUT, "crosswalk.json"), "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=0)
    with open(os.path.join(OUT, "audit.json"), "w", encoding="utf-8") as f:
        json.dump(audit, f, ensure_ascii=False, indent=1)
    for c, a in audit.items():
        print(f"{c:5s} ${a['dollars_total'] / 1e6:9.1f}M  matched {a['match_rate_named_canadian']:.2%} of named "
              f"Canadian payees  F5 {'pass' if a['f5_pass'] else 'FAIL'}  "
              + ", ".join(f"{k} ${v / 1e6:.1f}M" for k, v in a["dollars_by_outcome"].items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
