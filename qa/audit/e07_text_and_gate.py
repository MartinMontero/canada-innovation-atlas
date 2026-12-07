"""e07 - Reader-facing text and the display gate (M2, M3, M4, M8, M9, m10). No builder import.

Scans web/src (.ts/.tsx), web/public/data/layers.json and data/processed/chat/corpus.jsonl for wording the audit
asked to remove or add; reads the gate in pipeline/builders/emit.py as text; checks the five layers' display state.
Also tests the Ask corpus sentence splitter's regex (web/worker/corpus/chunk.ts:4) on the STAGES.md sentence.
Run:  .venv\\Scripts\\python -I qa\\audit\\e07_text_and_gate.py <repo root>
"""
import json
import os
import re
import sys

ROOT = os.path.abspath(sys.argv[1])
out_lines = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    out_lines.append(s)


src = {}
for d, _, fs in os.walk(os.path.join(ROOT, "web", "src")):
    for f in fs:
        if f.endswith((".ts", ".tsx")) and not f.endswith(".test.ts"):
            p = os.path.join(d, f)
            src[os.path.relpath(p, ROOT)] = open(p, encoding="utf-8").read()
layers = json.load(open(os.path.join(ROOT, "web", "public", "data", "layers.json"), encoding="utf-8"))
FIVE = ("patents_ip", "federal_reach", "tech_funding", "innovation_chain", "intl_patents")

pats = {
    "M2 'inventor home' / 'where inventors live' / 'domicile de l'inventeur'":
        r"inventor home|where inventors live|domicile de l.inventeur|domicile des inventeurs",
    "M3 'retention' as the measure name": r"IP retention|Domestic IP retention|Rétention de la PI|rétention de la PI",
    "M3 'still owned in Canada'": r"still owned in Canada|encore à des intérêts canadiens",
    "M3 'once patent data is live, an alarm'": r"Once patent data is live|Dès que les données sur les brevets",
    "M4 bare 'Patents per 100k'": r"\"Patents per 100k\"|\"Brevets pour 100 000 hab\.\"",
    "M8 'Venture capital and fast-growing firms'": r"Venture capital and fast-growing firms",
    "M8 'growth capital all run above'": r"growth capital all run above|capital de croissance sont tous",
    "M8 'BDC / Canada Growth Fund' inside the Reach definition": r"BDC / Canada Growth Fund|BDC / Fonds de croissance",
    "intl label without 'per year'": r"pct_patents_per_100k: \{ en: \"PCT applications per 100k\"",
}
for k, rx in pats.items():
    hits = [(f, src[f][:m.start()].count("\n") + 1) for f in src for m in re.finditer(rx, src[f])]
    cav = [(l, c) for l in FIVE for c in layers[l].get("caveats", []) if re.search(rx, c)]
    say(f"{k}: web/src hits {hits}; layers.json caveat hits {cav}")

say("\nM4 label:", re.search(r"patents_per_100k: \{[^}]*\}", src[os.path.join("web", "src", "i18n.ts")]).group(0))
say("intl labels:", re.findall(r"(?:pct|epo)_patents_per_100k: \{[^}]*\}", src[os.path.join("web", "src", "i18n.ts")]))
lw = re.search(r"intl_patents: \{ en: \"International \(PCT\)[^\"]*\"", src[os.path.join("web", "src", "components", "Shell.tsx")])
say("intl lens text (EN):", lw.group(0) if lw else None)

say("\n## Inspector: are notes of status 'ok' rendered?")
ins = src[os.path.join("web", "src", "components", "Inspector.tsx")]
say("  ", [ln.strip() for ln in ins.splitlines() if "metric-note" in ln])
say("  caveat claim:", [c for c in layers["federal_reach"]["caveats"] if "value notes" in c])

say("\n## m10: caveats rendered as lang=\"en\" in French mode")
sh = src[os.path.join("web", "src", "components", "Shell.tsx")]
say("  ", [ln.strip() for ln in sh.splitlines() if "caveats" in ln and "lang=" in ln])

say("\n## REACH.status text vs the hidden reason")
g = src[os.path.join("web", "src", "guide.ts")]
say("  ", re.search(r"status: \{\s*en: \"Not computable yet[^\"]*\"", g).group(0).replace("\n", " "))

say("\n## M9 gate (emit.py) and display state")
emit = open(os.path.join(ROOT, "pipeline", "builders", "emit.py"), encoding="utf-8").read()
i = emit.index('if layer.get("audit")')
say("  ", " | ".join(ln.strip() for ln in emit[i - 200:i + 420].splitlines()))
for l in FIVE:
    say(f"  {l}: display {layers[l]['display']}; audit key {layers[l].get('audit')!r}; reason {layers[l].get('reason')!r}")

say("\n## Ask corpus splitter (web/worker/corpus/chunk.ts:4) on the STAGES.md text")
s = ("The Canadian-owned share is the share whose current owners include a Canadian party. It mostly reflects who "
     "filed: 1.9% of applications with a Canadian applicant passed to foreign owners after filing. That share is shown.")
kept = re.findall(r"[^.!?]+[.!?]+(?:\s|$)|[^.!?]+$", s)
say("  kept:", "".join(kept))
corpus = open(os.path.join(ROOT, "data", "processed", "chat", "corpus.jsonl"), encoding="utf-8").read()
say("  corpus contains 'Canadian party. 9% of applications':", "Canadian party. 9% of applications" in corpus,
    "; contains '1.9% of applications':", "1.9% of applications" in corpus)

with open(os.path.join(ROOT, "qa", "audit", "e07_text_and_gate.out.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(out_lines) + "\n")
