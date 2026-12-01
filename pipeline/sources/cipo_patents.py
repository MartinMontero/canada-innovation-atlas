"""Worker D: CIPO patent data (open.canada.ca "Patent data", fe1dfbb9-0fc3-42ca-b2a9-6ca4c05dbac9).

Downloads the two tables the Patents & IP stage needs, snapshot 2024-10-11, as published (ZIP of CSV):
  PT_main             one row per Canadian patent document: filing date, grant date, status
  PT_interested_party inventors, owners and applicants with city, province, postal code and country

These cover patents filed with CIPO (in Canada) only; US filings (USPTO) and REGPAT stay blocked (ISSUES.md).
The host opic-cipo.ca omits an intermediate certificate; fetch.py verifies against the OS trust store.

Usage:  .venv\\Scripts\\python -m pipeline.sources.cipo_patents
"""
import sys

from pipeline.sources.fetch import download

WORKER = "D"
BASE = "https://opic-cipo.ca/cipo/client_downloads/Patent_CSV_2024_10_11/"
PARTS = ["PT_main_1_to_2000000_2024-10-11.zip", "PT_main_2000001_to_4000000_2024-10-11.zip",
         "PT_interested_party_1_to_2000000_2024-10-11.zip",
         "PT_interested_party_2000001_to_4000000_2024-10-11.zip"]


def main() -> int:
    ok = 0
    for name in PARTS:
        path = download(BASE + name, f"cipo/{name}", worker=WORKER,
                        source="CIPO patent data (open.canada.ca fe1dfbb9)", table_id=name.rsplit("_", 1)[0],
                        data_year="2024-10-11", timeout=1800,
                        notes="CIPO Patent data snapshot 2024-10-11 (Open Government Licence - Canada); "
                              "patents filed in Canada only")
        print(f"  {name}: {'ok' if path else 'FAILED'}")
        ok += bool(path)
    return 0 if ok == len(PARTS) else 1


if __name__ == "__main__":
    sys.exit(main())
