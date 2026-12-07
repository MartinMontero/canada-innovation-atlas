"""d10 - Does de-duplication on (owner_org, ref_number) merge distinct agreements? For keys whose rows carry more
than one agreement_number, count those in the reach/tech scope and the dollars on rows that the latest-amendment
rule drops although they belong to a different agreement_number."""
import csv
import os
import re
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PD = os.path.join(ROOT, "data", "raw", "open_canada", "432527ab-7aac-45b5-81d6-7597107a7013", "grants.csv")
SCOPE = re.compile(r"Industrial Research Assistance Program|Strategic Innovation Fund|Global Innovation Cluster|"
                   r"Innovation Superclusters? Initiative|artificial intelligence|intelligence artificielle|machine learning|"
                   r"apprentissage automatique|deep learning|apprentissage profond|\bquantum\b|\bquantique|semiconductor|"
                   r"semi-conducteur|semiconducteur|microelectronic|microélectronique", re.I)
AIC = re.compile(r"\bAI\b|\bIA\b")
csv.field_size_limit(10 ** 8)
rows = defaultdict(list)
with open(PD, encoding="utf-8-sig", newline="") as f:
    for r in csv.DictReader(f):
        rows[(r["owner_org"], r["ref_number"])].append(
            (int(r["amendment_number"]), r["agreement_number"].strip(), r["agreement_start_date"][:10], r["agreement_value"],
             bool(SCOPE.search(" ".join((r["prog_name_en"], r["agreement_title_en"], r["description_en"],
                                         r["prog_name_fr"], r["agreement_title_fr"], r["description_fr"])))
                  or AIC.search(r["description_en"] + " " + r["agreement_title_en"]))))
multi = {k: v for k, v in rows.items() if len({x[1] for x in v if x[1]}) > 1}
lost, n_scope = 0.0, 0
for k, v in multi.items():
    top = max(v, key=lambda x: x[0])
    if not top[4]:
        continue
    for agr in {x[1] for x in v if x[1]} - {top[1]}:
        cand = max((x for x in v if x[1] == agr), key=lambda x: x[0])
        if "2021-04-01" <= cand[2] <= "2025-03-31" and cand[4]:
            n_scope += 1
            try:
                lost += float(cand[3])
            except ValueError:
                pass
out = (f"keys with >1 distinct agreement_number: {len(multi):,}\n"
       f"in-scope (reach/tech text), in-window agreements dropped because another agreement_number shares the key: "
       f"{n_scope:,}, ${lost / 1e6:,.1f}M")
print(out)
open(os.path.join(os.path.dirname(__file__), "d10_ref_number_reuse.out.txt"), "w", encoding="utf-8").write(out + "\n")
