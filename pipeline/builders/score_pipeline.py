"""Phase 3: Atlas of Canadian Innovation scoring engine (SPEC §5.2-§5.4).

Percentiles
  * Each indicator becomes a 0-100 mid-rank percentile within the peer set
    (41 CMAs, or 76 ERs): p = 100 * (n_below + 0.5 * n_equal) / n. Median = 50.
  * Only status "ok" values are ranked. Estimated (imputed), n/a and blocked
    values are excluded, never zero-filled (CLAUDE.md rule 3).

Track 1 (General Innovation Chain): Science -> Patents & IP -> Startups -> Scaleup.
  * Stage score = mean of the stage's available indicator percentiles.
  * Strong: stage > 60.
  * Break: between ADJACENT stages that both have a score, the later stage is
    >= 20 points below an earlier stage that is > 50.
  * IP Leakage Warning: patent intensity > 60 and domestic IP retention < 40. NOT ASSESSABLE with CIPO data
    (audit M3, qa/VERIFICATION_REPORT.md §17): the Canadian-owned share mostly reflects who filed, ranges 80-100
    across peers, and only 1.9% of Canadian-filed applications moved abroad. The warning is never raised until a
    source that sees foreign filings and sales (REGPAT ownership, USPTO assignments) is added.
  * Outcome (only when all four stages have scores):
      Patents leaking abroad   IP leakage warning
      Science ahead of startups  break at Science->Patents or Patents->Startups
      Startups ahead of scaleups break at Startups->Scaleup
      Growth ahead of research   Scaleup >= Science + 20 and Science <= 50
      Chain works                every stage strong
      Low across stages / No clear break   otherwise
    Otherwise the outcome is "not computable" with the missing stages named.

Track 2 (Deep-Tech & Federal Reach)
  * Base = mean of available Science, Patents, Startups (flagged partial when one is missing).
  * Reach = percentile of federal reach intensity (GIC + IRAP + SIF + BDC/CGF).
  * Categories (only when Base and Reach both exist):
      Strong base, strong reach  base > 60 and reach > 60
      Base ahead of reach        base - reach >= 25
      Reach ahead of base        reach - base >= 25 and >= 3 active projects
      Small base                 base < 40
      In line                    otherwise

Usage:  .venv\\Scripts\\python -m pipeline.builders.score_pipeline
"""
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PROC = os.path.join(ROOT, "data", "processed")

STRONG, BREAK_DROP, BREAK_FROM, DISCONNECT = 60, 20, 50, 25
IP_PATENT_MIN, IP_RETENTION_MAX = 60, 40
IP_LEAKAGE_ASSESSABLE = False  # see the module docstring (audit M3)
SMALL_BASE = 40

# Indicators per stage. BIGS beneficiaries and high-growth density (the framework's choices) are published
# for Canada only, so the startup stage uses business openings (33-10-0270-01) and the scale-up stage uses
# locations with 100+ employees (33-10-1176-01), a size measure, alongside VC (blocked at CMA level, B4).
# Research chairs are the fifth science indicator (CUSTOM_SPEC C2).
STAGES = [
    ("science", ["science_works_per_100k", "science_top10_share_pct", "tricouncil_grants_per_capita",
                 "research_chairs_per_100k"]),
    ("patents", ["patents_per_100k"]),
    ("startups", ["ki_business_locations_per_1k", "business_opening_rate"]),
    ("scaleup", ["vc_per_capita", "large_employer_locations_per_10k"]),
]


def percentiles(values):
    """{id: value} -> {id: mid-rank percentile}. Values must be real numbers."""
    xs = sorted(values.values())
    n = len(xs)
    out = {}
    for k, v in values.items():
        below = sum(1 for x in xs if x < v)
        equal = sum(1 for x in xs if x == v)
        out[k] = round(100 * (below + 0.5 * equal) / n, 2)
    return out


def indicator_percentiles(regions):
    """{indicator: {region_id: percentile}} over the peer set, using only status 'ok' values."""
    peers = [r for r in regions if r.get("peer_set")]
    names = {k for _, inds in STAGES for k in inds} | {"ip_retention_pct", "federal_reach"}
    out = {}
    for ind in sorted(names):  # sorted: set order varies per run (hash seed), which made rebuilds differ
        vals = {r["id"]: r["metrics"][ind]["value"] for r in peers
                if ind in r["metrics"] and r["metrics"][ind]["status"] == "ok"}
        out[ind] = percentiles(vals) if len(vals) >= 3 else {}
    return out


def stage_scores(rid, pct, metrics):
    scores, detail = {}, {}
    for stage, inds in STAGES:
        used = {i: pct[i][rid] for i in inds if rid in pct.get(i, {})}
        missing = {i: (metrics.get(i) or {}).get("status", "not built") for i in inds if i not in used}
        scores[stage] = round(sum(used.values()) / len(used), 2) if used else None
        detail[stage] = {"score": scores[stage], "indicators": used, "missing": missing,
                         "strong": scores[stage] is not None and scores[stage] > STRONG}
    return scores, detail


def track1(scores, ip_retention_pct=None):
    order = [s for s, _ in STAGES]
    breaks = []
    for a, b in zip(order, order[1:]):
        sa, sb = scores.get(a), scores.get(b)
        if sa is not None and sb is not None and sa > BREAK_FROM and sa - sb >= BREAK_DROP:
            breaks.append({"from": a, "to": b, "drop": round(sa - sb, 2)})
    leak = (IP_LEAKAGE_ASSESSABLE and scores.get("patents") is not None and ip_retention_pct is not None
            and scores["patents"] > IP_PATENT_MIN and ip_retention_pct < IP_RETENTION_MAX)
    missing = [s for s in order if scores.get(s) is None]
    if missing:
        outcome = {"label": "not computable", "missing_stages": missing}
    elif leak:
        outcome = {"label": "Patents leaking abroad"}
    elif any(b["from"] in ("science", "patents") for b in breaks):
        outcome = {"label": "Science ahead of startups"}
    elif any(b["from"] == "startups" for b in breaks):
        outcome = {"label": "Startups ahead of scaleups"}
    elif scores["scaleup"] >= scores["science"] + BREAK_DROP and scores["science"] <= BREAK_FROM:
        outcome = {"label": "Growth ahead of research"}
    elif all(scores[s] > STRONG for s in order):
        outcome = {"label": "Chain works"}
    else:
        outcome = {"label": "Low across stages / No clear break"}
    return {"breaks": breaks, "ip_leakage_warning": bool(leak), "outcome": outcome}


def track2(scores, reach, active_projects=None):
    parts = [scores.get(s) for s in ("science", "patents", "startups")]
    avail = [p for p in parts if p is not None]
    base = round(sum(avail) / len(avail), 2) if avail else None
    partial = base is not None and len(avail) < 3
    if base is None or reach is None:
        missing = (["base"] if base is None else []) + (["reach"] if reach is None else [])
        return {"base": base, "base_partial": partial, "reach": reach,
                "category": {"label": "not computable", "missing": missing}}
    if base > STRONG and reach > STRONG:
        label = "Strong base, strong reach"
    elif base - reach >= DISCONNECT:
        label = "Base ahead of reach"
    elif reach - base >= DISCONNECT and (active_projects or 0) >= 3:
        label = "Reach ahead of base"
    elif base < SMALL_BASE:
        label = "Small base"
    else:
        label = "In line"
    return {"base": base, "base_partial": partial, "reach": reach, "category": {"label": label}}


def score_level(level):
    regions = json.load(open(os.path.join(PROC, "metrics", f"{level}.json"), encoding="utf-8"))
    pct = indicator_percentiles(regions)
    out = []
    for r in regions:
        if not r.get("peer_set"):
            continue
        scores, detail = stage_scores(r["id"], pct, r["metrics"])
        ipr = r["metrics"].get("ip_retention_pct", {})
        reach = pct.get("federal_reach", {}).get(r["id"])
        out.append({
            "id": r["id"], "name": r["name"], "level": level, "stages": detail,
            "track1": track1(scores, ipr.get("value") if ipr.get("status") == "ok" else None),
            "track2": track2(scores, reach),
        })
    return out, pct


def main() -> int:
    os.makedirs(os.path.join(PROC, "scores"), exist_ok=True)
    for level in ("cma", "er"):
        scored, pct = score_level(level)
        with open(os.path.join(PROC, "scores", f"{level}.json"), "w", encoding="utf-8") as fh:
            json.dump({"rules": {"strong": STRONG, "break_drop": BREAK_DROP, "break_from": BREAK_FROM,
                                 "disconnect": DISCONNECT, "ip_leakage": [IP_PATENT_MIN, IP_RETENTION_MAX],
                                 "ip_leakage_assessable": IP_LEAKAGE_ASSESSABLE,
                                 "small_base": SMALL_BASE},
                       "indicators_ranked": {k: len(v) for k, v in pct.items()},
                       "regions": scored}, fh, ensure_ascii=False, indent=1)
        outcomes = {}
        for s in scored:
            outcomes[s["track1"]["outcome"]["label"]] = outcomes.get(s["track1"]["outcome"]["label"], 0) + 1
        print(f"  {level}: {len(scored)} peer regions; indicators ranked {dict((k, len(v)) for k, v in pct.items() if v)}; "
              f"track1 outcomes {outcomes}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
