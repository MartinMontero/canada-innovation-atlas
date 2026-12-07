"""CIFAR AI Chairs roster parser (pipeline/sources/atlas_of_ai.py)."""
from pipeline.sources import atlas_of_ai as ai

# Card markup as cifar.ca serves it (2026-12-06), indentation trimmed; the last card is FacetWP's template card.
CARD = """<div class="component_bio_card_loop  component-bio-card-loop" data-js-bio_card_loop="">
<div class="bio-card grid-item">
<div class="bio-card-wrapper">
<div class="bio-attr-image">
<a href="https://cifar.ca/bios/{slug}/" aria-label="{name}. View Profile">
<img width="160" height="160" src="https://cifar.ca/x.jpg" class="wp-post-image" alt="About {name}">
</a>
<h2 class="bio-attr-title">{name}</h2>
</div>
<div class="fl-post-text">
<div class="separator"></div>
<h3 class="bio-attr-subtitle">Canada CIFAR AI Chair</h3>
<div class="bio-atts small">{program}</div>
<div class="bio-atts small">
<span>{affil}</span>\t\t\t\t</div>
<div class="bio-atts small">
<span>{country}</span>\t\t\t\t</div>
</div>
</div>
</div>
</div>
"""


def page(tmp_path, cards):
    p = tmp_path / "chairs_p1.html"
    p.write_text("<!DOCTYPE html><html><body>\n" + "".join(CARD.format(**c) for c in cards) + "</body></html>\n",
                 encoding="utf-8")
    return str(p)


def test_parse_chairs_reads_every_field(tmp_path):
    path = page(tmp_path, [
        {"slug": "ife-adebara", "name": "Ife Adebara", "program": "Pan-Canadian AI Strategy",
         "affil": "Amii<br>University of Alberta", "country": "Canada<br>Nigeria"},
        {"slug": "kelsey-allen", "name": "Kelsey Allen",
         "program": "Learning in Machines &amp; Brains<br>Pan-Canadian AI Strategy",
         "affil": "University of British Columbia<br>Vector Institute", "country": "Canada"},
        {"slug": "x", "name": "{{ name }}", "program": "", "affil": "", "country": ""},
    ])
    chairs = ai.parse_chairs([path])
    assert [c["name"] for c in chairs] == ["Ife Adebara", "Kelsey Allen"]
    a, k = chairs
    assert a["affiliations"] == ["Amii", "University of Alberta"]
    assert a["country"] == "Canada|Nigeria"
    assert a["bio_url"] == "https://cifar.ca/bios/ife-adebara/"
    assert k["program"] == "Learning in Machines & Brains|Pan-Canadian AI Strategy"
    assert k["country"] == "Canada"
