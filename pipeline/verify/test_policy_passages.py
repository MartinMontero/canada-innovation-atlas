from pipeline.builders import policy_passages as pp

HTML = """<html><head><meta name="dcterms.modified" content="2026-11-04"></head><body>
<nav>Skip me</nav><main><h1 id="top">Chapter 3: Science and innovation</h1><p>First paragraph.</p>
<h2 id="s1">Strategic Response Fund</h2><p>Second paragraph.</p>
<table><caption>Table 3.1 Example caption</caption><tr><th>Item</th><th>Amount</th></tr><tr><td>A</td><td>B</td></tr></table>
</main><footer>Skip me too</footer></body></html>"""


def test_sections_follow_headings_and_skip_chrome():
    secs = pp.html_sections(HTML)
    assert [s[0] for s in secs] == ["Chapter 3: Science and innovation", "Strategic Response Fund"]
    assert secs[1][1] == "s1"
    text = " ".join(" ".join(s[2]) for s in secs)
    assert "Skip me" not in text


def test_tables_kept_whole_with_caption():
    secs = pp.html_sections(HTML)
    table = [p for p in secs[1][2] if p.startswith("Table 3.1")]
    assert table == ["Table 3.1 Example caption | Item | Amount | A | B"]


def test_modified_date():
    assert pp.modified_date(HTML) == "2026-11-04"


def test_chunk_limits():
    paras = ["word " * 150] * 3
    assert [len(c.split()) for c in pp.chunk(paras)] == [300, 150]


def test_budget_chapter_filter():
    assert pp.keep_budget_chapter("Chapter 3: Science and innovation", "en")
    assert not pp.keep_budget_chapter("Chapter 9: Defence", "en")
    assert pp.keep_budget_chapter("Chapitre 3 : Science et innovation", "fr")


def test_modified_date_from_page_footer_and_body_fallback():
    html = '<html><title>T | Site</title><body><h1>A</h1><p>Body text.</p><time property="dateModified">2026-11-05</time></body></html>'
    assert pp.modified_date(html) == "2026-11-05"
    assert pp.html_sections(html)[0][0:1] == ("A",)
    assert pp.page_title(html) == "T"
