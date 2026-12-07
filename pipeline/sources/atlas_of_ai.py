"""Atlas of AI sources (CUSTOM_SPEC C6): AI compute sites and AI talent.

* AI compute: BC AI Ecosystem Compass open dataset (https://bc-aicompass.ca/ecosystem.json,
  CC BY 4.0, credit bc-aicompass.ca). Every record carries its sourceUrl and sourceDate.
  Coverage is British Columbia only, so compute is shown as BC site markers, never as a
  national metric.
* AI talent: the Canada CIFAR AI Chairs roster (https://cifar.ca/ai/canada-cifar-ai-chairs/,
  two pages of 100). cifar.ca refuses automated clients (HTTP 403). We do not work around
  that: the owner saves the two pages from a browser into data/raw/cifar/ as
  chairs_p1.html (the page) and chairs_p2.html (the page with ?fwp_paged=2), and this
  script only parses those saved files.

Usage:  .venv\\Scripts\\python -m pipeline.sources.atlas_of_ai
"""
import html
import json
import os
import re

import sys

from pipeline.sources.fetch import RAW, download, log_issue, now_iso, record

WORKER = "E"
COMPASS_URL = "https://bc-aicompass.ca/ecosystem.json"
CIFAR_URL = "https://cifar.ca/ai/canada-cifar-ai-chairs/"
CIFAR_PAGES = {"chairs_p1.html": CIFAR_URL, "chairs_p2.html": CIFAR_URL + "?fwp_paged=2"}
CIFAR_CAPTURE_NOTE = ("page saved from a browser session (cifar.ca refuses automated clients); the 2026-12-06 copies "
                      "were captured by Claude in the app's browser at the owner's request and hold the page's <title>, "
                      "the FacetWP settings script (total_rows) and every chair card, indentation whitespace trimmed")


def fetch_compass():
    path = download(COMPASS_URL, "bcaicompass/ecosystem.json", worker=WORKER, source="BC AI Ecosystem Compass",
                    table_id="ecosystem.json", data_year=None, notes="CC BY 4.0, credit bc-aicompass.ca; BC only")
    if not path:
        return None
    d = json.load(open(path, encoding="utf-8"))
    compute = [r for r in d["organizations"] if r.get("category") == "Compute & Infrastructure"] \
        if "organizations" in d else []
    print(f"  BC AI Compass: {d.get('count')} records, generated {d.get('generated')}, licence {d.get('license')}")
    return d


def owner_saved(url, rel):
    """Register a roster page the owner saved from a browser (cifar.ca refuses automated clients)."""
    dest = os.path.join(RAW, rel)
    if not os.path.exists(dest):
        log_issue(WORKER, "CIFAR AI Chairs", url,
                  f"owner-saved page missing: save it from a browser as data/raw/{rel} (cifar.ca refuses automated clients)")
        return None
    record({"local_path": "data/raw/" + rel.replace("\\", "/"), "source": "CIFAR (Canada CIFAR AI Chairs roster)",
            "source_url": url, "table_id": "Canada CIFAR AI Chairs", "data_year": None, "fetched_at": now_iso(),
            "http_status": None, "sha256": None, "bytes": None, "is_estimated": False,
            "worker": WORKER, "notes": CIFAR_CAPTURE_NOTE})
    return dest


def parse_chairs(paths):
    chairs = []
    for p in paths:
        t = open(p, encoding="utf-8", errors="ignore").read()
        # One chunk per card, up to the next card. (Ending a card at four closing </div> tags cut off the
        # country block, whose own </div> is the first of the run of closing tags.)
        for c in t.split('<div class="bio-card grid-item">')[1:]:
            name = re.search(r'bio-attr-title">([^<]+)<', c)
            if not name or "{{" in name.group(1):
                continue  # template card
            sub = re.search(r'bio-attr-subtitle">([^<]+)<', c)
            link = re.search(r'href="(https://cifar\.ca/bios/[^"]+)"', c)
            atts = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<br\s*/?>", "|", a))).strip()
                    for a in re.findall(r'<div class="bio-atts small">\s*(?:<span>)?(.*?)(?:</span>)?\s*</div>', c, flags=re.S)]
            affiliations = [x.strip() for x in (atts[1] if len(atts) > 1 else "").split("|") if x.strip()]
            chairs.append({"name": html.unescape(name.group(1).strip()), "title": sub and sub.group(1).strip(),
                           "program": atts[0] if atts else None, "affiliations": affiliations,
                           "country": atts[2] if len(atts) > 2 else None, "bio_url": link and link.group(1)})
    return chairs


def fetch_cifar():
    paths = [p for rel, url in CIFAR_PAGES.items() if (p := owner_saved(url, f"cifar/{rel}"))]
    if len(paths) != len(CIFAR_PAGES):
        return None
    first = open(paths[0], encoding="utf-8", errors="ignore").read()
    total = re.search(r'"total_rows"\s*:\s*(\d+)', first)
    chairs = parse_chairs(paths)
    dedup = {c["bio_url"] or c["name"]: c for c in chairs}
    out = {"extracted_at": now_iso(), "source_url": CIFAR_URL, "page_total_rows": int(total.group(1)) if total else None,
           "chairs": sorted(dedup.values(), key=lambda c: c["name"])}
    if out["page_total_rows"] and len(out["chairs"]) != out["page_total_rows"]:
        log_issue(WORKER, "CIFAR AI Chairs", CIFAR_URL,
                  f"parsed {len(out['chairs'])} chairs but the page reports {out['page_total_rows']}")
    rel = "cifar/chairs.extract.json"
    with open(os.path.join(RAW, rel), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
    record({"local_path": "data/raw/" + rel, "source": "CIFAR (extracted)", "source_url": CIFAR_URL,
            "table_id": "Canada CIFAR AI Chairs", "data_year": None, "fetched_at": now_iso(), "http_status": 200,
            "sha256": None, "bytes": None, "is_estimated": False, "worker": WORKER,
            "notes": "chairs parsed from the two saved roster pages; re-parse to audit"})
    print(f"  CIFAR AI Chairs: {len(out['chairs'])} parsed, page says {out['page_total_rows']}")
    return out


def main() -> int:
    a = fetch_compass()
    b = fetch_cifar()
    return 0 if a and b else 1


if __name__ == "__main__":
    sys.exit(main())
