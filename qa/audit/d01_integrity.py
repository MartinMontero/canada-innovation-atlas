"""d01 - Manifest sha256 / bytes for the raw files behind the F10-gated layers, and provenance fields."""
import hashlib
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
m = json.load(open(os.path.join(ROOT, "data", "manifest.json"), encoding="utf-8"))
ds = m["datasets"]
entries = ds if isinstance(ds, list) else list(ds.values())
TARGETS = ["data/raw/population/2021_92-151_X.zip", "data/raw/population/ldb_000b21a_e.zip",
           "data/raw/population/92-151-g2021001-eng.pdf", "data/raw/statcan/98100015-eng.zip",
           "data/raw/statcan/98100019-eng.zip", "data/raw/boundaries/fsa_2021.geojson",
           "data/raw/boundaries/cma_ca_2021.geojson", "data/raw/boundaries/er_2021.geojson",
           "data/raw/open_canada/432527ab-7aac-45b5-81d6-7597107a7013/grants.csv",
           "data/raw/statcan/17100148-eng.zip", "data/raw/statcan/17100150-eng.zip",
           "data/raw/statcan/33101176-eng.zip"] + \
          [f"data/raw/cipo/{n}" for n in sorted(os.listdir(os.path.join(ROOT, "data", "raw", "cipo")))]
lines = []
for t in TARGETS:
    es = [e for e in entries if e.get("local_path") == t]
    p = os.path.join(ROOT, t)
    if not os.path.exists(p):
        lines.append(f"MISSING ON DISK {t}")
        continue
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 22), b""):
            h.update(chunk)
    size = os.path.getsize(p)
    if not es:
        lines.append(f"NO MANIFEST ENTRY {t} ({size:,} bytes)")
        continue
    e = es[-1]
    prov = {k: e.get(k) for k in ("source_url", "table_id", "data_year", "fetched_at", "is_estimated")}
    ok = e.get("sha256") == h.hexdigest() and (e.get("bytes") in (None, size))
    lines.append(f"{'OK ' if ok else 'BAD'} {t}: entries {len(es)}, sha {e.get('sha256', '')[:12]} vs disk "
                 f"{h.hexdigest()[:12]}, bytes {e.get('bytes')} vs {size}; provenance {prov}")
out = "\n".join(lines)
print(out)
open(os.path.join(os.path.dirname(__file__), "d01_integrity.out.txt"), "w", encoding="utf-8").write(out + "\n")
