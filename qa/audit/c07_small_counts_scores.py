"""c07: science stage scores vs small counts (top-10% share instability) for ERs and CMAs. No network."""
import json, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
for lvl in ("er", "cma"):
    M = {r["id"]: r for r in json.load(open(os.path.join(ROOT, f"data/processed/metrics/{lvl}.json"), encoding="utf-8"))}
    S = json.load(open(os.path.join(ROOT, f"data/processed/scores/{lvl}.json"), encoding="utf-8"))
    print(f"== {lvl}: peers ranked on science_top10_share_pct: {S['indicators_ranked'].get('science_top10_share_pct') if isinstance(S['indicators_ranked'], dict) else S['indicators_ranked']}")
    rows = []
    for r in S["regions"]:
        m = M[r["id"]]["metrics"]
        d = (m.get("science_works_2021_2025") or {}).get("value")
        st = r["stages"]["science"]
        if st["score"] is None: continue
        rows.append((d, r["name"], m["science_works_per_100k"]["value"], m["science_top10_share_pct"]["value"], st["indicators"], st["score"]))
    rows.sort(key=lambda x: x[0])
    for x in rows[:14]:
        print(f"  D={x[0]:6d} {x[1][:34]:34s} per100k={x[2]:8.1f} top10share={x[3]} indicators={x[4]} science_stage={x[5]}")
    top = sorted(rows, key=lambda x: -x[5])[:8]
    print("  highest science stage:", [(x[1][:20], x[5], x[0]) for x in top])
