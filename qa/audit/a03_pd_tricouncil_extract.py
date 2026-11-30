"""Stream the 2.46 GB Proactive Disclosure grants.csv (never loaded fully) and extract tri-council rows
(owner_org nserc-crsng / sshrc-crsh / cihr-irsc) to a small CSV in the scratch output dir given as argv[1].
Also tallies owner_org totals and amendment structure."""
import csv, sys, os, collections
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SRC = os.path.join(ROOT, "data", "raw", "open_canada", "432527ab-7aac-45b5-81d6-7597107a7013", "grants.csv")
out_dir = sys.argv[1]
os.makedirs(out_dir, exist_ok=True)
csv.field_size_limit(10**9)
KEEP = ("ref_number", "amendment_number", "amendment_date", "agreement_type", "recipient_type", "recipient_legal_name",
        "research_organization_name", "recipient_country", "recipient_province", "recipient_city", "recipient_postal_code",
        "prog_name_en", "agreement_number", "agreement_value", "agreement_start_date", "agreement_end_date", "owner_org")
orgs = collections.Counter(); n = 0
with open(SRC, encoding="utf-8-sig", newline="") as fh, open(os.path.join(out_dir, "pd_tricouncil.csv"), "w", encoding="utf-8", newline="") as out:
    r = csv.DictReader(fh); w = csv.DictWriter(out, KEEP); w.writeheader()
    for row in r:
        n += 1
        o = row.get("owner_org") or ""
        orgs[o] += 1
        if o in ("nserc-crsng", "sshrc-crsh", "cihr-irsc"):
            w.writerow({k: row.get(k, "") for k in KEEP})
print("rows", n)
for o, c in orgs.most_common(40):
    print(o, c)
