"""Recompute sha256 and byte size for every manifest entry; report mismatches and files present on disk but not in manifest."""
import hashlib, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
man = json.load(open(os.path.join(ROOT, "data", "manifest.json"), encoding="utf-8"))
listed = set()
ok = bad = nohash = 0
for d in man["datasets"]:
    p = os.path.join(ROOT, d["local_path"]); listed.add(os.path.normpath(p))
    if not os.path.exists(p):
        print("MISSING", d["local_path"]); bad += 1; continue
    size = os.path.getsize(p)
    if d.get("sha256") is None:
        nohash += 1
        print(f"NOHASH  {d['local_path']} bytes_manifest={d.get('bytes')} bytes_disk={size}")
        continue
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 22), b""):
            h.update(chunk)
    match = h.hexdigest() == d["sha256"] and size == d.get("bytes")
    ok += match; bad += (not match)
    print(("OK      " if match else "MISMATCH"), d["local_path"], size, d.get("bytes"), h.hexdigest()[:12], d["sha256"][:12])
print(f"\nsha256 OK={ok} BAD={bad} NOHASH={nohash}")
for dp, _, fs in os.walk(os.path.join(ROOT, "data", "raw")):
    for f in fs:
        p = os.path.normpath(os.path.join(dp, f))
        if p not in listed:
            print("UNLISTED", os.path.relpath(p, ROOT), os.path.getsize(p))
