"""Worker D: venture capital (CVCA), Global Innovation Clusters (ISED), patents.

* CVCA: the public "Venture Capital Q3 2026" page carries the YTD Q3 2026
  provincial heat map (deals, average deal, total $M). Saved raw, then parsed.
* ISED: Global Innovation Clusters landing page, saved raw; headline program
  figures are extracted with their surrounding text for Phase 2 checking.
* Patents: PatentsView bulk files moved to the USPTO Open Data Portal (the old
  S3 bucket returns 403), and OECD REGPAT is released on request. Both need a
  key or a request, so this worker only probes and logs them.

Usage:  .venv\\Scripts\\python -m pipeline.sources.clusters_vc_patents
"""
import html
import json
import os
import re
import sys

from pipeline.sources.fetch import RAW, download, log_issue, now_iso, record, request

WORKER = "D"
CVCA_URL = "https://intelligence.cvca.ca/reports/venture-capital/2026/q3"
ISED_GIC_URL = "https://ised-isde.canada.ca/site/global-innovation-clusters/en"
PATENT_PROBES = [
    ("USPTO PatentsView (legacy S3)", "https://s3.amazonaws.com/data.patentsview.org/download/g_assignee_disambiguated.tsv.zip"),
]

PROVINCES = [
    "Alberta", "British Columbia", "Manitoba", "New Brunswick", "Newfoundland and Labrador",
    "Nova Scotia", "Northwest Territories", "Nunavut", "Ontario", "Prince Edward Island",
    "Quebec", "Saskatchewan", "Yukon",
]


def page_text(path):
    raw = open(path, encoding="utf-8", errors="ignore").read()
    raw = re.sub(r"<script.*?</script>|<style.*?</style>", " ", raw, flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", raw))).strip()


def num(s):
    return float(s.replace(",", ""))


def parse_cvca(text):
    out = {"period": None, "canada_total_label": None, "canada_deals": None, "provinces": {}}
    m = re.search(r"(YTD Q\d \d{4}) Venture Capital Heat Map Canada Total \$([\d.,]+)B (\d+) deals", text)
    if m:
        out["period"], out["canada_total_label"], out["canada_deals"] = m.group(1), f"${m.group(2)}B", int(m.group(3))
    for prov in PROVINCES:
        pm = re.search(re.escape(prov) + r" (\d+) \$ ([\d.,]+) million \$ ([\d.,]+)", text)
        if pm:
            out["provinces"][prov] = {"deals": int(pm.group(1)), "avg_deal_cad_m": num(pm.group(2)),
                                      "total_cad_m": num(pm.group(3))}
    prov = out["provinces"]
    out["sum_provinces_cad_m"] = round(sum(p["total_cad_m"] for p in prov.values()), 1)
    out["sum_provinces_deals"] = sum(p["deals"] for p in prov.values())
    top4 = ["Ontario", "Quebec", "British Columbia", "Alberta"]
    if all(p in prov for p in top4) and out["sum_provinces_cad_m"]:
        t4 = sum(prov[p]["total_cad_m"] for p in top4)
        out["top4_cad_m"] = round(t4, 1)
        out["top4_share_pct"] = round(100 * t4 / out["sum_provinces_cad_m"], 2)
    out["provinces_parsed"] = len(prov)
    return out


def fetch_cvca():
    path = download(CVCA_URL, "cvca/venture-capital-2026-q3.html", worker=WORKER, source="CVCA Intelligence",
                    table_id="VC Q3 2026", data_year="YTD Q3 2026", notes="public report page with provincial heat map")
    if not path:
        return None
    parsed = parse_cvca(page_text(path))
    if parsed["provinces_parsed"] != len(PROVINCES) or parsed["canada_deals"] is None:
        log_issue(WORKER, "CVCA heat map parse", CVCA_URL,
                  f"parsed {parsed['provinces_parsed']}/{len(PROVINCES)} provinces; canada_deals={parsed['canada_deals']}")
    out = os.path.join(RAW, "cvca", "venture-capital-2026-q3.parsed.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(dict(parsed, source_url=CVCA_URL, parsed_at=now_iso()), fh, indent=2)
    record({"local_path": "data/raw/cvca/venture-capital-2026-q3.parsed.json", "source": "CVCA Intelligence (parsed)",
            "source_url": CVCA_URL, "table_id": "VC Q3 2026 heat map", "data_year": "YTD Q3 2026",
            "fetched_at": now_iso(), "http_status": 200, "sha256": None, "bytes": os.path.getsize(out),
            "is_estimated": False, "worker": WORKER, "notes": "parsed from the saved HTML; re-parse to audit"})
    print(f"  CVCA: {parsed['period']} {parsed['canada_total_label']} {parsed['canada_deals']} deals; "
          f"provinces {parsed['provinces_parsed']}; sum ${parsed['sum_provinces_cad_m']}M / {parsed['sum_provinces_deals']} deals; "
          f"top4 {parsed.get('top4_share_pct')}%")
    return parsed


def fetch_ised():
    path = download(ISED_GIC_URL, "ised/global-innovation-clusters.html", worker=WORKER, source="ISED",
                    table_id="Global Innovation Clusters", data_year=None, notes="program landing page")
    if not path:
        return None
    text = page_text(path)
    snippets = []
    for kw in ("projects", "partners", "co-invest", "as of", "DIGITAL", "Protein Industries", "NGen", "Scale AI", "Ocean"):
        for m in re.finditer(re.escape(kw), text, flags=re.I):
            snippets.append({"keyword": kw, "context": text[max(0, m.start() - 160): m.end() + 160]})
            break
    out = os.path.join(RAW, "ised", "global-innovation-clusters.snippets.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump({"source_url": ISED_GIC_URL, "parsed_at": now_iso(), "snippets": snippets}, fh, indent=2, ensure_ascii=False)
    record({"local_path": "data/raw/ised/global-innovation-clusters.snippets.json", "source": "ISED (extracted)",
            "source_url": ISED_GIC_URL, "table_id": "Global Innovation Clusters", "data_year": None,
            "fetched_at": now_iso(), "http_status": 200, "sha256": None, "bytes": os.path.getsize(out),
            "is_estimated": False, "worker": WORKER, "notes": "keyword context extracted for Phase 2 checks"})
    print(f"  ISED GIC: {len(snippets)} keyword snippets saved")
    return snippets


CLUSTER_PAGES = {
    "DIGITAL": "https://ised-isde.canada.ca/site/global-innovation-clusters/en/canadas-digital-technology-cluster",
    "Protein Industries Canada": "https://ised-isde.canada.ca/site/global-innovation-clusters/en/canadas-protein-industries-cluster",
    "NGen": "https://ised-isde.canada.ca/site/global-innovation-clusters/en/canadas-advanced-manufacturing-cluster",
    "Scale AI": "https://ised-isde.canada.ca/site/global-innovation-clusters/en/canadas-ai-powered-supply-chains-cluster-scale-ai",
    "Ocean Supercluster": "https://ised-isde.canada.ca/site/global-innovation-clusters/en/canadas-ocean-cluster",
}
LOCATION_CUES = re.compile(r"[^.]{0,200}\b(headquarter\w*|based in|located in|head office|offices? in)\b[^.]{0,200}\.", re.I)


def fetch_cluster_pages():
    """ISED page per cluster; keep every sentence that states where the cluster is based."""
    out = {}
    for name, url in CLUSTER_PAGES.items():
        slug = url.rsplit("/", 1)[-1]
        path = download(url, f"ised/{slug}.html", worker=WORKER, source="ISED", table_id=f"GIC {name}",
                        data_year=None, notes="cluster detail page (hub location)")
        if not path:
            continue
        text = page_text(path)
        out[name] = {"source_url": url, "local_path": f"data/raw/ised/{slug}.html",
                     "location_sentences": [m.group(0).strip() for m in LOCATION_CUES.finditer(text)][:6]}
    rel = "ised/cluster_locations.extract.json"
    with open(os.path.join(RAW, rel), "w", encoding="utf-8") as fh:
        json.dump({"extracted_at": now_iso(), "clusters": out}, fh, indent=2, ensure_ascii=False)
    record({"local_path": "data/raw/" + rel, "source": "ISED (extracted)", "source_url": ISED_GIC_URL,
            "table_id": "GIC hub locations", "data_year": None, "fetched_at": now_iso(), "http_status": 200,
            "sha256": None, "bytes": None, "is_estimated": False, "worker": WORKER,
            "notes": "location sentences extracted from each cluster page; re-extract from the saved HTML to audit"})
    for name, v in out.items():
        print(f"  {name}: {v['location_sentences'][:2]}")
    return out


# Head-office pages on each cluster's own website (ISED's pages name no location; finding B6).
CLUSTER_SITES = {
    "DIGITAL": "https://digitalsupercluster.ca/",
    "Protein Industries Canada": "https://www.proteinindustriescanada.ca/",
    "NGen": "https://www.ngen.ca/contact",
    "Scale AI": "https://www.scaleai.ca/contact",
    "Ocean Supercluster": "https://oceansupercluster.ca/contact",
}
POSTAL = re.compile(r"\b([A-Z]\d[A-Z]) ?(\d[A-Z]\d)\b")


def fetch_cluster_hubs():
    """Save each cluster's page and extract the Canadian postal code(s) it states."""
    out = {}
    for name, url in CLUSTER_SITES.items():
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        path = download(url, f"clusters/{slug}.html", worker=WORKER, source=f"{name} website",
                        table_id=f"GIC hub {name}", data_year=None, notes="cluster head-office page")
        if not path:
            continue
        codes = sorted({f"{a} {b}" for a, b in POSTAL.findall(page_text(path))})
        if len(codes) != 1:
            log_issue(WORKER, f"cluster hub {name}", url, f"expected one postal code, found {codes}")
        out[name] = {"source_url": url, "local_path": f"data/raw/clusters/{slug}.html", "postal_codes": codes}
    rel = "clusters/hubs.extract.json"
    with open(os.path.join(RAW, rel), "w", encoding="utf-8") as fh:
        json.dump({"extracted_at": now_iso(), "hubs": out}, fh, indent=2, ensure_ascii=False)
    record({"local_path": "data/raw/" + rel, "source": "Global Innovation Cluster websites (extracted)",
            "source_url": "https://ised-isde.canada.ca/site/global-innovation-clusters/en", "table_id": "GIC hub postal codes",
            "data_year": None, "fetched_at": now_iso(), "http_status": 200, "sha256": None, "bytes": None,
            "is_estimated": False, "worker": WORKER, "notes": "postal codes regex-extracted from the saved pages"})
    for n, v in out.items():
        print(f"  {n}: {v['postal_codes']}")
    return out


def probe_patents():
    for label, url in PATENT_PROBES:
        try:
            with request(url, timeout=60) as resp:
                print(f"  {label}: HTTP {resp.status}")
        except Exception as exc:
            log_issue(WORKER, label, url, f"{exc}; bulk files moved to the USPTO Open Data Portal "
                      "(https://data.uspto.gov/), which needs a signed-in USPTO.gov account with MFA and an "
                      "API key from https://data.uspto.gov/apikey")
    log_issue(WORKER, "OECD REGPAT", "https://forms.office.com/r/1tUjVJUdu6",
              "REGPAT is released on request via an OECD form (linked from "
              "https://www.oecd.org/en/data/datasets/intellectual-property-statistics.html); the owner submits it "
              "and downloads the files from OECD's password-protected server")
    print("  patents: PatentsView and REGPAT need a key or access request (logged)")


def main() -> int:
    cvca = fetch_cvca()
    gic = fetch_ised()
    fetch_cluster_hubs()
    probe_patents()
    print(f"Worker D: cvca={'OK' if cvca else 'FAIL'} ised={'OK' if gic else 'FAIL'} patents=BLOCKED (see data/ISSUES.md)")
    return 0 if cvca and gic else 1


if __name__ == "__main__":
    sys.exit(main())
