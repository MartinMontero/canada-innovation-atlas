"""Phase 4: Key Findings cards, generated from verified data (CUSTOM_SPEC C7).

No hand-written numbers: every figure in a card is read from
data/processed/metrics/*.json at build time, and only from layers that
layers.json allows to display. Text templates are bilingual (EN/FR); the
numbers are formatted per language.

Usage:  .venv\\Scripts\\python -m pipeline.builders.findings
"""
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PROC = os.path.join(ROOT, "data", "processed")


def fmt(v, lang, decimals=0):
    s = f"{v:,.{decimals}f}"
    if lang == "fr":
        s = s.replace(",", " ").replace(".", ",")  # narrow no-break space thousands, decimal comma
    return s


def ok(r, key):
    v = r["metrics"].get(key) or {}
    return v.get("status") == "ok" and v.get("value") is not None


def build():
    cma = json.load(open(os.path.join(PROC, "metrics", "cma.json"), encoding="utf-8"))
    pr = json.load(open(os.path.join(PROC, "metrics", "pr.json"), encoding="utf-8"))
    cmas = [r for r in cma if r["cmatype"] == "B"]
    cards = []

    # 1. GDP per capita, among CMAs whose GDP and population share boundaries (no vintage flag).
    clean = [r for r in cmas if ok(r, "gdp_per_capita") and not r["metrics"]["gdp_boundary_flag"]["value"]]
    top = max(clean, key=lambda r: r["metrics"]["gdp_per_capita"]["value"])
    v = top["metrics"]["gdp_per_capita"]["value"]
    cards.append({
        "id": "gdp_per_capita_top", "layer": "economy_gdp", "metric": "gdp_per_capita",
        "highlight": {"level": "cma", "ids": [top["id"]]}, "year": "2022", "source": "36-10-0468-01 / 17-10-0148-01",
        "title": {"en": "Highest GDP per person", "fr": "PIB par habitant le plus élevé"},
        "text": {
            "en": f"{top['name']} has the highest GDP per person among the {len(clean)} CMAs whose GDP and population "
                  f"use the same boundaries: ${fmt(v, 'en')} in 2022.",
            "fr": f"{top['name']} affiche le PIB par habitant le plus élevé parmi les {len(clean)} RMR dont le PIB et la "
                  f"population utilisent les mêmes limites : {fmt(v, 'fr')} $ en 2022.",
        },
        "caveat": {"en": f"{len(cmas) - len(clean)} CMAs are excluded because their GDP uses older boundaries.",
                   "fr": f"{len(cmas) - len(clean)} RMR sont exclues, car leur PIB repose sur des limites plus anciennes."},
    })

    # 2. Knowledge-intensive business density.
    ki = [r for r in cmas if ok(r, "ki_business_locations_per_1k")]
    ki.sort(key=lambda r: -r["metrics"]["ki_business_locations_per_1k"]["value"])
    a, b = ki[0], ki[-1]
    va, vb = a["metrics"]["ki_business_locations_per_1k"]["value"], b["metrics"]["ki_business_locations_per_1k"]["value"]
    cards.append({
        "id": "ki_density_range", "layer": "business_density", "metric": "ki_business_locations_per_1k",
        "highlight": {"level": "cma", "ids": [a["id"], b["id"]]}, "year": "June 2026", "source": "33-10-1176-01 NAICS 51+54",
        "title": {"en": "Knowledge-intensive businesses", "fr": "Entreprises à forte intensité de savoir"},
        "text": {
            "en": f"{a['name']} has {fmt(va, 'en', 1)} information, professional, scientific and technical business "
                  f"locations per 1,000 people, {fmt(va / vb, 'en', 1)}× the rate in {b['name']} ({fmt(vb, 'en', 1)}).",
            "fr": f"{a['name']} compte {fmt(va, 'fr', 1)} établissements des secteurs de l'information et des services "
                  f"professionnels, scientifiques et techniques pour 1 000 habitants, soit {fmt(va / vb, 'fr', 1)} fois "
                  f"le taux de {b['name']} ({fmt(vb, 'fr', 1)}).",
        },
        "caveat": {"en": "Counts are business locations with employees, not firms.",
                   "fr": "Il s'agit d'établissements avec employés, et non d'entreprises."},
    })

    # 3. Venture capital concentration (provinces).
    vc = [r for r in pr if ok(r, "vc_musd")]
    total = sum(r["metrics"]["vc_musd"]["value"] for r in vc)
    vc.sort(key=lambda r: -r["metrics"]["vc_musd"]["value"])
    top4 = vc[:4]
    share = 100 * sum(r["metrics"]["vc_musd"]["value"] for r in top4) / total
    zero = [r for r in vc if r["metrics"]["vc_deals"]["value"] == 0]
    cards.append({
        "id": "vc_concentration", "layer": "venture_capital", "metric": "vc_musd",
        "highlight": {"level": "pr", "ids": [r["id"] for r in top4]}, "year": "YTD Q3 2026", "source": "CVCA",
        "title": {"en": "Venture capital is concentrated", "fr": "Le capital de risque est concentré"},
        "text": {
            "en": f"{', '.join(r['name'] for r in top4[:-1])} and {top4[-1]['name']} received {fmt(share, 'en', 2)}% of "
                  f"the ${fmt(total, 'en', 1)}M invested in the first nine months of 2026; {len(zero)} provinces and "
                  f"territories recorded no deals.",
            "fr": f"Quatre provinces ({', '.join(r['name_fr'] for r in top4)}) ont reçu {fmt(share, 'fr', 2)} % des "
                  f"{fmt(total, 'fr', 1)} M$ investis au cours des neuf premiers mois de 2026; {len(zero)} provinces et "
                  f"territoires n'ont enregistré aucune transaction.",
        },
        "caveat": {"en": "CVCA publishes provinces only, so the map cannot show venture capital by city.",
                   "fr": "La CVCA ne publie que des données provinciales; la carte ne peut donc pas montrer le capital de risque par ville."},
    })

    # 4. R&D intensity (GERD as % of GDP), provinces with a published value.
    gerd = [r for r in pr if ok(r, "gerd_pct_gdp")]
    gerd.sort(key=lambda r: -r["metrics"]["gerd_pct_gdp"]["value"])
    hi, lo = gerd[0], gerd[-1]
    yr = hi["metrics"]["gerd_pct_gdp"]["year"]
    cards.append({
        "id": "gerd_range", "layer": "economy_gdp", "metric": "gerd_pct_gdp",
        "highlight": {"level": "pr", "ids": [hi["id"], lo["id"]]}, "year": yr, "source": "27-10-0359-01",
        "title": {"en": "R&D intensity varies widely", "fr": "L'intensité de R-D varie beaucoup"},
        "text": {
            "en": f"R&D spending was {fmt(hi['metrics']['gerd_pct_gdp']['value'], 'en', 1)}% of GDP in {hi['name']} "
                  f"and {fmt(lo['metrics']['gerd_pct_gdp']['value'], 'en', 1)}% in {lo['name']} ({yr}).",
            "fr": f"Dépenses de R-D en pourcentage du PIB ({yr}) : {hi['name_fr']}, "
                  f"{fmt(hi['metrics']['gerd_pct_gdp']['value'], 'fr', 1)} %; {lo['name_fr']}, "
                  f"{fmt(lo['metrics']['gerd_pct_gdp']['value'], 'fr', 1)} %.",
        },
        "caveat": {"en": f"{len(pr) - len(gerd)} provinces or territories have no published value.",
                   "fr": f"{len(pr) - len(gerd)} provinces ou territoires n'ont pas de valeur publiée."},
    })
    return cards


def main() -> int:
    layers = json.load(open(os.path.join(ROOT, "web", "public", "data", "layers.json"), encoding="utf-8")) \
        if os.path.exists(os.path.join(ROOT, "web", "public", "data", "layers.json")) else None
    cards = build()
    if layers:
        hidden = [c["id"] for c in cards if not layers[c["layer"]]["display"]]
        if hidden:
            raise RuntimeError(f"findings use hidden layers: {hidden}")
    os.makedirs(os.path.join(PROC, "findings"), exist_ok=True)
    with open(os.path.join(PROC, "findings", "findings.json"), "w", encoding="utf-8") as fh:
        json.dump(cards, fh, ensure_ascii=False, indent=1)
    for c in cards:
        print(" ", c["id"], "|", c["text"]["en"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
