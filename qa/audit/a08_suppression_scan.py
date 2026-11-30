"""Count suppressed / flagged cells (STATUS, SYMBOL, empty VALUE) in every StatCan table, and list the GEO grain."""
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import RAW, statcan  # noqa: E402

for f in sorted(os.listdir(os.path.join(RAW, "statcan"))):
    if not f.endswith("-eng.zip"):
        continue
    pid = f[:8]
    n = 0
    status, symbol = collections.Counter(), collections.Counter()
    empty = 0
    grain = collections.Counter()
    years = set()
    for r in statcan(pid):
        n += 1
        if r.get("STATUS"):
            status[r["STATUS"]] += 1
        if r.get("SYMBOL"):
            symbol[r["SYMBOL"]] += 1
        if r.get("VALUE", "") == "":
            empty += 1
        grain[(r.get("DGUID") or "")[4:9] or "none"] += 1
        years.add(r["REF_DATE"])
    print(f"{pid}: rows={n:,} empty VALUE={empty:,} STATUS={dict(status)} SYMBOL={dict(symbol)} "
          f"REF_DATE {min(years)}..{max(years)} DGUID types={dict(grain.most_common(6))}")
