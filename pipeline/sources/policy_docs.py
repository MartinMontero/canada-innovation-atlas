"""Policy documents for the "Ask the atlas" corpus (owner-approved list, 2026-12-03; spec section 5.3).

Downloads each approved page to data/raw/policy/<doc_id>/ and records it in data/manifest.json. Federal web
pages are reproduced under the Government of Canada terms and conditions (non-commercial reproduction with
attribution); open.canada.ca records under the Open Government Licence - Canada; StatCan metadata under the
Statistics Canada Open Licence. Stops a document on any HTTP error and logs it (CLAUDE.md rule 4).

Usage:  .venv\\Scripts\\python -m pipeline.sources.policy_docs
"""
import json
import os
import re
import sys
from urllib.parse import quote, urljoin

from pipeline.sources.fetch import RAW, ROOT, download, get_json, log_issue, now_iso, record, request

GOC_TERMS = "Government of Canada terms and conditions (non-commercial reproduction with attribution)"
OGL = "Open Government Licence - Canada"
STATCAN = "Statistics Canada Open Licence"
WORKER = "policy_docs"

# (doc_id, publisher, title, lang, url). Budget TOCs are expanded to their chapter pages at fetch time.
# SIF: the approved URL now redirects to the Strategic Response Fund page; the official French page is the
# hreflang alternate advertised by that page (the approved FR URL returns 404). IRAP: nrc.canada.ca answers
# every automated request with HTTP 403 (logged in data/ISSUES.md); its description comes from open.canada.ca.
PAGES = [
    ("budget2026", "Finance Canada", "Budget 2026", "en", "https://budget.canada.ca/2026/report-rapport/toc-tdm-en.html"),
    ("budget2026", "Finances Canada", "Budget 2026", "fr", "https://budget.canada.ca/2026/report-rapport/toc-tdm-fr.html"),
    ("sif", "ISED", "Strategic Innovation Fund (page now titled Strategic Response Fund)", "en",
     "https://ised-isde.canada.ca/site/ised/en/programs-and-initiatives/strategic-response-fund"),
    ("sif", "ISDE", "Fonds stratégique pour l'innovation (page : Fonds de réponse stratégique)", "fr",
     "https://ised-isde.canada.ca/site/isde/fr/programmes-initiatives/fonds-reponse-strategique"),
    # The SRF FAQ states that the SRF replaces SIF (owner approved adding it, 2026-12-06).
    ("sif", "ISED", "Strategic Response Fund FAQ (SRF replaces the Strategic Innovation Fund)", "en",
     "https://ised-isde.canada.ca/site/ised/en/programs-and-initiatives/strategic-response-fund/frequently-asked-questions"),
    ("sif", "ISDE", "Foire aux questions du Fonds de réponse stratégique (succède au Fonds stratégique pour l'innovation)", "fr",
     "https://ised-isde.canada.ca/site/isde/fr/programmes-initiatives/fonds-reponse-strategique/foire-aux-questions"),
    ("gic", "ISED", "Global Innovation Clusters", "en", "https://ised-isde.canada.ca/site/global-innovation-clusters/en"),
    ("gic", "ISDE", "Grappes d'innovation mondiales", "fr", "https://ised-isde.canada.ca/site/grappes-dinnovation-mondiales/fr"),
    ("crc", "TIPS", "Canada Research Chairs", "en", "https://www.chairs-chaires.gc.ca/program-programme/index-eng.aspx"),
    ("crc", "SPIIE", "Chaires de recherche du Canada", "fr", "https://www.chairs-chaires.gc.ca/program-programme/index-fra.aspx"),
    ("cerc", "TIPS", "Canada Excellence Research Chairs", "en", "https://www.cerc.gc.ca/about-au_sujet/index-eng.aspx"),
    ("cerc", "SPIIE", "Chaires d'excellence en recherche du Canada", "fr", "https://www.cerc.gc.ca/about-au_sujet/index-fra.aspx"),
]
# open.canada.ca dataset descriptions (EN and FR in one record). Resource ids and resource URLs (both
# taken from data/manifest.json) are resolved to their packages.
CKAN_PACKAGES = [("cihr", "49edb1d7-5cb4-4fa7-897c-515d1aad5da3"), ("pd_grants", "432527ab-7aac-45b5-81d6-7597107a7013"),
                 ("irap", "a828eab4-5449-4ae5-a92f-e33b09da6934")]
CKAN_RESOURCES = [("nserc", "fe4ee9fe-5f07-4a35-b2e2-646b6abf521e"), ("sshrc", "e041d7d9-7133-4558-9ffd-3151c18f5df6")]
CKAN_RESOURCE_URLS = [("cipo", "https://opic-cipo.ca/cipo/client_downloads/IP_Horizon_Resources/PT_Data_Dictionary.zip")]
CKAN = "https://open.canada.ca/data/api/action/"
WDS = "https://www150.statcan.gc.ca/t1/wds/rest/getCubeMetadata"
CHAPTER = re.compile(r'href="([^"#]+-(?:en|fr)\.html)"')


def fetch_page(doc_id, publisher, title, lang, url):
    stem = re.sub(r"\.(html?|aspx)$", "", url.rstrip("/").split("/")[-1].lower())
    rel = f"policy/{doc_id}/{lang}-{re.sub(r'[^a-z0-9]+', '-', stem).strip('-')}.html"
    path = download(url, rel, worker=WORKER, source=f"{publisher}: {title}", table_id=doc_id,
                    notes=f"lang={lang}; licence={GOC_TERMS}")
    if path is None:
        log_issue(WORKER, publisher, url, "download failed; document skipped (no substitute)")
    return path


def main() -> int:
    for doc_id, publisher, title, lang, url in PAGES:
        path = fetch_page(doc_id, publisher, title, lang, url)
        if path and doc_id == "budget2026":
            html = open(path, encoding="utf-8", errors="replace").read()
            for href in sorted(set(CHAPTER.findall(html))):
                full = urljoin(url, href)
                if full.startswith("https://budget.canada.ca/2026/report-rapport/") and "toc-tdm" not in full:
                    fetch_page(doc_id, publisher, title, lang, full)
    packages = list(CKAN_PACKAGES)
    for doc_id, rid in CKAN_RESOURCES:
        _, res = get_json(f"{CKAN}resource_show?id={rid}")
        packages.append((doc_id, res["result"]["package_id"]))
    for doc_id, url in CKAN_RESOURCE_URLS:
        _, found = get_json(f"{CKAN}resource_search?query=url:{quote(url, safe='')}")
        found = found["result"]["results"]
        if not found:
            log_issue(WORKER, "open.canada.ca CKAN", url, "no open.canada.ca resource has this URL; description skipped")
            continue
        packages.append((doc_id, found[0]["package_id"]))
    for doc_id, pid in packages:
        download(f"{CKAN}package_show?id={pid}", f"policy/{doc_id}/package.json", worker=WORKER,
                 source="open.canada.ca CKAN", table_id=pid, notes=f"licence={OGL}")
    with open(os.path.join(ROOT, "web", "public", "data", "provenance.json"), encoding="utf-8") as fh:
        provenance = json.load(fh)
    tables = sorted({i["table_id"] for i in provenance["inputs"]
                     if re.fullmatch(r"\d{2}-\d{2}-\d{4}-\d{2}", i.get("table_id") or "")})
    for tid in tables:
        pid = int(tid.replace("-", "")[:8])
        body = json.dumps([{"productId": pid}]).encode()
        dest = os.path.join(RAW, "policy", "statcan", f"{pid}.json")
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        try:
            with request(WDS, data=body, headers={"Content-Type": "application/json"}) as r:
                data = r.read()
        except Exception as exc:  # noqa: BLE001 - logged, never substituted
            log_issue(WORKER, "Statistics Canada WDS", WDS, f"getCubeMetadata {tid}: {exc}")
            continue
        with open(dest, "wb") as fh:
            fh.write(data)
        record({"local_path": os.path.relpath(dest, ROOT).replace("\\", "/"),
                "source": "Statistics Canada WDS getCubeMetadata", "source_url": WDS, "table_id": tid,
                "data_year": None, "fetched_at": now_iso(), "http_status": 200, "is_estimated": False,
                "worker": WORKER, "notes": f"productId={pid}; licence={STATCAN}"})
    return 0


if __name__ == "__main__":
    sys.exit(main())
