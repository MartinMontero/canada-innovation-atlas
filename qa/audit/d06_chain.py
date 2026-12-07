"""d06 - Re-derive innovation-chain stage scores and Track 1 labels from regions.json (no builder import).

Own mid-rank percentile, own stage means, own diagnosis rules (as written in docs / score_pipeline docstring).
Compares every CMA and ER with web/public/data/scores.json; prints 6 CMAs by hand; checks N/A handling,
small bases, the reachability of the leakage alarm, and how ERs are presented.
"""
import json
import os
from collections import Counter

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
WEB = os.path.join(ROOT, "web", "public", "data")
out_lines = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    out_lines.append(s)


STAGES = {"science": ["science_works_per_100k", "science_top10_share_pct", "tricouncil_grants_per_capita",
                      "research_chairs_per_100k"],
          "patents": ["patents_per_100k"],
          "startups": ["ki_business_locations_per_1k", "business_opening_rate"],
          "scaleup": ["vc_per_capita", "large_employer_locations_per_10k"]}
ORDER = list(STAGES)
reg = json.load(open(os.path.join(WEB, "regions.json"), encoding="utf-8"))
sc = json.load(open(os.path.join(WEB, "scores.json"), encoding="utf-8"))


def pct(vals):
    xs = list(vals.values())
    return {k: 100 * (sum(x < v for x in xs) + 0.5 * sum(x == v for x in xs)) / len(xs) for k, v in vals.items()}


def label(s, ret):
    br = [(a, b) for a, b in zip(ORDER, ORDER[1:]) if s[a] is not None and s[b] is not None and s[a] > 50 and s[a] - s[b] >= 20]
    miss = [k for k in ORDER if s[k] is None]
    if miss:
        return "not computable", br
    if s["patents"] > 60 and ret is not None and ret < 40:
        return "Patents leaking abroad", br
    if any(a in ("science", "patents") for a, _ in br):
        return "Science ahead of startups", br
    if any(a == "startups" for a, _ in br):
        return "Startups ahead of scaleups", br
    if s["scaleup"] >= s["science"] + 20 and s["science"] <= 50:
        return "Growth ahead of research", br
    if all(s[k] > 60 for k in ORDER):
        return "Chain works", br
    return "Low across stages / No clear break", br


for lvl in ("cma", "er"):
    peers = [r for r in reg[lvl] if r.get("peer_set")]
    say(f"## {lvl}: peer set {len(peers)}")
    P = {}
    for ind in sorted({i for v in STAGES.values() for i in v} | {"ip_retention_pct"}):
        vals = {r["id"]: r["metrics"][ind]["value"] for r in peers
                if r["metrics"].get(ind, {}).get("status") == "ok" and isinstance(r["metrics"][ind]["value"], (int, float))}
        P[ind] = pct(vals) if len(vals) >= 3 else {}
        stt = Counter(r["metrics"].get(ind, {}).get("status", "absent") for r in peers)
        say(f"  {ind}: ranked {len(P[ind])}; statuses {dict(stt)}")
    stored = {r["id"]: r for r in sc[lvl]["regions"]}
    mism = 0
    labels = Counter()
    for r in peers:
        s = {}
        for st, inds in STAGES.items():
            used = [P[i][r["id"]] for i in inds if r["id"] in P[i]]
            s[st] = sum(used) / len(used) if used else None
        ret = r["metrics"].get("ip_retention_pct", {})
        lab, br = label(s, ret.get("value") if ret.get("status") == "ok" else None)
        labels[lab] += 1
        t = stored[r["id"]]
        for st in ORDER:
            a, b = s[st], t["stages"][st]["score"]
            if (a is None) != (b is None) or (a is not None and abs(a - b) > 0.011):
                mism += 1
                say(f"   MISMATCH {r['name']} {st}: mine {a} stored {b}")
        if lab != t["track1"]["outcome"]["label"]:
            mism += 1
            say(f"   LABEL MISMATCH {r['name']}: mine {lab} stored {t['track1']['outcome']['label']}")
    say(f"  mismatches vs scores.json: {mism}; labels {dict(labels)}")
    if lvl == "cma":
        say("  hand detail:")
        for uid in ("535", "462", "505", "541", "825", "205", "705"):
            r = next(x for x in peers if x["id"] == uid)
            parts = {st: {i: round(P[i][uid], 1) if uid in P[i] else r["metrics"].get(i, {}).get("status")
                          for i in inds} for st, inds in STAGES.items()}
            t = stored[uid]
            say(f"   {r['name']}: {parts} -> stages "
                f"{ {st: t['stages'][st]['score'] for st in ORDER} } -> {t['track1']['outcome']['label']} "
                f"breaks {t['track1']['breaks']} ret {r['metrics']['ip_retention_pct'].get('value')}")
    rets = [r["metrics"]["ip_retention_pct"]["value"] for r in peers if r["metrics"].get("ip_retention_pct", {}).get("status") == "ok"]
    say(f"  ip_retention_pct among peers: min {min(rets)}, max {max(rets)}; leakage alarm (<40) reachable: {min(rets) < 40}")
    # small base: smallest science / patents bases among peers with a stage score
    small = sorted((r["metrics"]["population"]["value"], r["name"], stored[r["id"]]["stages"]["patents"]["score"])
                   for r in peers)[:4]
    say(f"  smallest peers (pop 2025, name, patents stage): {small}")
    # single-indicator stages
    one = Counter(len(stored[r["id"]]["stages"][st]["indicators"]) for r in peers for st in ORDER if stored[r["id"]]["stages"][st]["score"] is not None)
    say(f"  indicators per scored stage (count of stages by #indicators): {dict(one)}")
    # zero-fill check: any stage score present with every indicator missing?
    zf = [(r["id"], st) for r in peers for st in ORDER
          if stored[r["id"]]["stages"][st]["score"] is not None and not stored[r["id"]]["stages"][st]["indicators"]]
    say(f"  stages scored with no indicator (zero-fill): {zf}")

with open(os.path.join(os.path.dirname(__file__), "d06_chain.out.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(out_lines) + "\n")
