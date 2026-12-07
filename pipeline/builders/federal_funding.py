"""Federal grants and contributions (Proactive Disclosure) by place: technology areas and federal reach.

Source: open.canada.ca "Proactive Disclosure - Grants and Contributions" (432527ab..., grants.csv), no network.
These are COMMITMENTS (agreement_value over the life of an agreement), never mixed with the councils'
annual payments (SPEC F6). Each agreement is deduplicated to its latest amendment first (F6).

  tech_funding       CUSTOM_SPEC C4: agreements whose programme name, title or description names a strategy
                     area (artificial intelligence / machine learning, quantum, semiconductors), English or
                     French. Shown as its own lens; not part of the Track 1 score.
  federal_reach      Track 2: NRC-IRAP, the Strategic Innovation Fund and the Global Innovation Clusters
                     (and the Innovation Superclusters Initiative they grew from). BDC and the Canada Growth
                     Fund are Crown corporations outside Proactive Disclosure, so they are not included.

Window: agreements starting in fiscal 2021-22 to 2024-25 (2021-04-01 to 2025-03-31), recipients in Canada with
a valid postal code, placed by population-weighted FSA (F10). Annual mean of committed dollars.

Writes data/processed/inputs/federal_funding.json and federal_funding_audit.json (no recipient names).

Usage:  .venv\\Scripts\\python -m pipeline.builders.federal_funding
"""
import csv
import json
import os
import re
import sys
from collections import defaultdict

from pipeline.builders import fsa_fallback

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PD = os.path.join(ROOT, "data", "raw", "open_canada", "432527ab-7aac-45b5-81d6-7597107a7013", "grants.csv")
OUT = os.path.join(ROOT, "data", "processed", "inputs")
START, END = "2021-04-01", "2025-03-31"
YEARS = 4
POSTAL = re.compile(r"^([A-Z]\d[A-Z])\s?\d[A-Z]\d$")

AREAS = {
    "ai": re.compile(r"artificial intelligence|intelligence artificielle|machine learning|apprentissage automatique|"
                     r"deep learning|apprentissage profond", re.I),
    "quantum": re.compile(r"\bquantum\b|\bquantique", re.I),
    "semiconductors": re.compile(r"semiconductor|semi-conducteur|semiconducteur|microelectronic|microélectronique", re.I),
}
AI_ACRONYM = re.compile(r"\bAI\b|\bIA\b")  # upper case only, on the original text

REACH = {
    "irap": re.compile(r"Industrial Research Assistance Program", re.I),
    # Proactive Disclosure names SIF agreements by stream: "SIF Stream 1- R&D", "FIS Volet 1", "FSI Volet 2",
    # "Fonds stratégique pour l'innovation" (audit C1, qa/VERIFICATION_REPORT.md §17). No other programme name in
    # the file matches these acronyms (checked 2026-12-07). Strategic Response Fund agreements, SIF's successor, all
    # start after the window.
    "sif": re.compile(r"\bSIF\b|\bFIS\b|\bFSI\b|Strategic Innovation Fund|Fonds strat\S*gique pour l.innovation", re.I),
    "gic": re.compile(r"Global Innovation Cluster|Innovation Superclusters? Initiative", re.I),
}

# National pass-through organisations (audit M5, qa/VERIFICATION_REPORT.md §17): they re-grant or serve members across
# Canada, but Proactive Disclosure places the whole agreement at their office. Every Global Innovation Cluster agreement
# goes to a cluster organisation, so all of them count too. They are flagged, never removed.
INTERMEDIARY = re.compile(r"Canadian Institute for Advanced Research|\bCIFAR\b|\bMitacs\b|Digital Research Alliance|"
                          r"Alliance de recherche num|Canadian Microelectronics Corporation|CMC Microsystems|"
                          r"Supercluster|Supergrappe", re.I)
DOMINANT = 0.5  # one agreement above half of a place's total is stated beside the value
SITES = os.path.join(os.path.dirname(__file__), "agreement_sites.json")


def collapse(s: str) -> str:
    return " ".join((s or "").split())


def named_sites(agreements, places=None):
    """Re-audit R1: reviewed large agreements whose own description names the site. Returns
    {(owner_org, ref_number): weights} placing each at the named place. Fails loudly if a quote is not in the
    agreement's text or a place does not resolve to exactly one CMA/ER, so the list cannot drift silently."""
    places = places if places is not None else fsa_fallback.csd_places(centres=True)
    out = {}
    for s in json.load(open(SITES, encoding="utf-8"))["agreements"]:
        key = (s["owner_org"], s["ref_number"])
        if key not in agreements:
            raise ValueError(f"agreement_sites: {key} is not in Proactive Disclosure")
        if collapse(s["quote"]) not in collapse(agreements[key][6]):
            raise ValueError(f"agreement_sites: quote for {key} is not in the agreement's text")
        match = places.get((s["province"], fsa_fallback.norm(s["place"], cut_comma=False)), set())
        if len(match) != 1:
            raise ValueError(f"agreement_sites: {s['place']} resolves to {len(match)} places, not one")
        cma, er = next(iter(match))
        out[key] = {"cma": {cma: 1.0} if cma else {}, "er": {er: 1.0}, "outside_cma": 0.0 if cma else 1.0}
    return out


def latest_agreements():
    csv.field_size_limit(10 ** 8)
    latest = {}
    with open(PD, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            key = (r["owner_org"], r["ref_number"])
            try:
                amend = int(r["amendment_number"] or 0)
            except ValueError:
                amend = 0
            if key not in latest or amend >= latest[key][0]:
                text = " ".join((r["prog_name_en"], r["prog_name_fr"], r["agreement_title_en"], r["agreement_title_fr"],
                                 r["description_en"], r["description_fr"]))
                latest[key] = (amend, r["agreement_start_date"], r["recipient_country"], r["recipient_postal_code"],
                               r["agreement_value"], r["prog_name_en"] + " " + r["prog_name_fr"], text,
                               r["recipient_legal_name"] + " " + r["recipient_operating_name"])
    return latest


def build():
    weights, fallback = fsa_fallback.placement_weights()  # F10 plus postal areas with no residents (audit M1)
    keys = list(AREAS) + ["tech_total"] + list(REACH) + ["reach_total"]
    extra = ("reach_agreements", "tech_agreements", "reach_top", "tech_top", "reach_intermediary", "tech_intermediary")
    acc = {lvl: defaultdict(lambda: {k: 0.0 for k in keys} | {k: 0.0 for k in extra}) for lvl in ("cma", "er")}
    audit = defaultdict(float)
    agreements = latest_agreements()
    sites = named_sites(agreements)
    for key, (_amend, start, country, postal, value, prog, text, recipient) in agreements.items():
        if not (START <= (start or "")[:10] <= END):
            continue
        try:
            dollars = float(value)
        except (TypeError, ValueError):
            continue
        areas = [a for a, rx in AREAS.items() if rx.search(text)]
        if "ai" not in areas and AI_ACRONYM.search(text):
            areas.append("ai")
        reach = [k for k, rx in REACH.items() if rx.search(prog)]
        if not areas and not reach:
            continue
        audit["agreements_tagged"] += 1
        audit["dollars_tagged"] += dollars
        for k in reach:
            audit[f"dollars_{k}"] += dollars
        m = POSTAL.match((postal or "").strip().upper())
        w = weights.get(m.group(1)) if m and (country or "CA") == "CA" else None
        if key in sites:  # the agreement's own text names the site (re-audit R1)
            w = sites[key]
            audit["dollars_placed_at_named_site"] += dollars
        if w is None:
            audit["dollars_not_placed"] += dollars
            continue
        audit["dollars_placed"] += dollars
        if key not in sites and m.group(1) in fallback:
            audit["dollars_placed_by_fallback"] += dollars
        passthrough = "gic" in reach or bool(INTERMEDIARY.search(recipient))
        audit["dollars_to_intermediaries"] += dollars * passthrough
        for lvl in ("cma", "er"):
            for uid, share in w[lvl].items():
                row = acc[lvl][uid]
                for a in areas:
                    row[a] += dollars * share
                if areas:
                    row["tech_total"] += dollars * share
                    row["tech_agreements"] += share
                    row["tech_top"] = max(row["tech_top"], dollars * share)
                    row["tech_intermediary"] += dollars * share * passthrough
                for k in reach:
                    row[k] += dollars * share
                if reach:
                    row["reach_total"] += dollars * share
                    row["reach_agreements"] += share
                    row["reach_top"] = max(row["reach_top"], dollars * share)
                    row["reach_intermediary"] += dollars * share * passthrough
    out = {}
    for lvl, d in acc.items():
        out[lvl] = {uid: {k: round(v, 2) if k.endswith("_agreements") else round(v / YEARS, 2) for k, v in row.items()}
                    | {"year": "fiscal 2021-22 to 2024-25", "source": "Proactive Disclosure G&C (commitments)"}
                    for uid, row in d.items()}
    audit = {k: round(v, 1) for k, v in audit.items()}
    audit["placed_share_of_dollars"] = round(audit.get("dollars_placed", 0) / audit["dollars_tagged"], 4)
    return out, audit


def main() -> int:
    out, audit = build()
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "federal_funding.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    with open(os.path.join(OUT, "federal_funding_audit.json"), "w", encoding="utf-8") as f:
        json.dump(audit, f, indent=1)
    print(json.dumps(audit, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
