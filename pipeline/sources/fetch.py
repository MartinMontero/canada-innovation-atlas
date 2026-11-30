"""Shared download helper for every Phase 1 worker.

Every request:
  * sends a descriptive custom User-Agent (StatCan blocks Python's default),
  * records URL, HTTP status, SHA-256, size, vintage and fetch time in
    data/manifest.json,
  * logs failures to data/ISSUES.md instead of raising silently.

Standard library only.
"""
import datetime as _dt
import hashlib
import json
import os
import time
import urllib.error
import urllib.request

# Verify TLS against the operating system trust store (some government hosts, e.g.
# opic-cipo.ca, omit an intermediate certificate that the OS store can resolve).
# Verification stays ON; this only changes which trust store is used.
try:
    import truststore

    truststore.inject_into_ssl()
except ImportError:  # pragma: no cover - requirements.txt pins it
    pass

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RAW = os.path.join(ROOT, "data", "raw")
MANIFEST = os.path.join(ROOT, "data", "manifest.json")
ISSUES = os.path.join(ROOT, "data", "ISSUES.md")
LOCK = MANIFEST + ".lock"

USER_AGENT = "canada-innovation-atlas/0.1 (open-data research pipeline; python-urllib)"


def now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat()


class _Lock:
    """Cross-process lock via an exclusive lock file (workers run in parallel)."""

    def __enter__(self):
        deadline = time.time() + 60
        while True:
            try:
                self.fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                return self
            except FileExistsError:
                if time.time() > deadline:
                    raise TimeoutError(f"could not acquire {LOCK}")
                time.sleep(0.1)

    def __exit__(self, *exc):
        os.close(self.fd)
        os.remove(LOCK)


def _load_manifest() -> dict:
    try:
        with open(MANIFEST, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        return {"schema_version": 1, "datasets": []}


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def record(entry: dict) -> None:
    """Upsert a manifest entry keyed by local_path. Every entry gets a sha256 (Phase 2 finding F4)."""
    local = os.path.join(ROOT, entry.get("local_path", ""))
    if not entry.get("sha256") and os.path.isfile(local):
        entry["sha256"] = sha256_file(local)
        entry["bytes"] = os.path.getsize(local)
    with _Lock():
        man = _load_manifest()
        man["datasets"] = [d for d in man["datasets"] if d.get("local_path") != entry.get("local_path")]
        man["datasets"].append(entry)
        man["datasets"].sort(key=lambda d: d.get("local_path", ""))
        tmp = MANIFEST + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(man, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        os.replace(tmp, MANIFEST)


def backfill_hashes() -> int:
    """Add sha256/bytes to manifest entries that lack them. Returns how many were filled."""
    with _Lock():
        man = _load_manifest()
        n = 0
        for d in man["datasets"]:
            p = os.path.join(ROOT, d.get("local_path", ""))
            if not d.get("sha256") and os.path.isfile(p):
                d["sha256"], d["bytes"], n = sha256_file(p), os.path.getsize(p), n + 1
        tmp = MANIFEST + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(man, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        os.replace(tmp, MANIFEST)
    return n


def prune_missing() -> int:
    """Drop manifest entries whose local file no longer exists. Returns how many were dropped."""
    with _Lock():
        man = _load_manifest()
        keep = [d for d in man["datasets"] if os.path.exists(os.path.join(ROOT, d.get("local_path", "")))]
        dropped = len(man["datasets"]) - len(keep)
        man["datasets"] = keep
        tmp = MANIFEST + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(man, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        os.replace(tmp, MANIFEST)
    return dropped


def log_issue(worker: str, source: str, url: str, problem: str) -> None:
    with _Lock():
        with open(ISSUES, "a", encoding="utf-8") as fh:
            fh.write(f"\n- **{now_iso()} · {worker} · {source}**: {problem}  \n  URL: `{url}`\n")


def request(url: str, data: bytes = None, headers: dict = None, timeout: int = 120):
    hdrs = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, headers=hdrs)
    return urllib.request.urlopen(req, timeout=timeout)


def get_json(url: str, data=None, headers=None, timeout: int = 120):
    body = json.dumps(data).encode() if data is not None else None
    h = {"Content-Type": "application/json"} if body else {}
    h.update(headers or {})
    with request(url, data=body, headers=h, timeout=timeout) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def download(url: str, rel_path: str, *, worker: str, source: str, table_id: str = None,
             data_year=None, is_estimated: bool = False, notes: str = None,
             retries: int = 3, timeout: int = 300, headers: dict = None) -> str:
    """Download url to data/raw/<rel_path>. Returns local path, or None on failure."""
    dest = os.path.join(RAW, rel_path)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            sha = hashlib.sha256()
            size = 0
            with request(url, headers=headers, timeout=timeout) as resp, open(dest + ".part", "wb") as out:
                status = resp.status
                while True:
                    chunk = resp.read(1 << 20)
                    if not chunk:
                        break
                    sha.update(chunk)
                    out.write(chunk)
                    size += len(chunk)
            os.replace(dest + ".part", dest)
            record({
                "local_path": "data/raw/" + rel_path.replace("\\", "/"),
                "source": source,
                "source_url": url,
                "table_id": table_id,
                "data_year": data_year,
                "fetched_at": now_iso(),
                "http_status": status,
                "sha256": sha.hexdigest(),
                "bytes": size,
                "is_estimated": is_estimated,
                "worker": worker,
                "notes": notes,
            })
            return dest
        except urllib.error.HTTPError as exc:
            last_err = f"HTTP {exc.code} {exc.reason}"
            if exc.code in (401, 403, 404):
                break
        except Exception as exc:  # network errors, timeouts
            last_err = f"{type(exc).__name__}: {exc}"
        time.sleep(2 * attempt)
    if os.path.exists(dest + ".part"):
        os.remove(dest + ".part")
    log_issue(worker, source, url, f"download failed after retries ({last_err})")
    return None
