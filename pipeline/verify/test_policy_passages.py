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


def test_budget_keeps_every_section(tmp_path, monkeypatch):
    # owner ruling 2026-12-06: no Budget 2026 section is excluded from the corpus
    d = tmp_path / "budget2026"
    d.mkdir()
    words = " ".join(["word"] * 250)
    (d / "en-chap9-en.html").write_text(
        f"<html><title>Chapter 9 | Budget</title><body><main><h2 id='d'>Strengthening Canada's defence industrial base</h2>"
        f"<p>{words}</p><h2 id='a'>Delivering the benefits of AI for all Canadians</h2><p>{words}</p></main></body></html>",
        encoding="utf-8")
    monkeypatch.setattr(pp, "RAW", str(tmp_path))
    monkeypatch.setattr(pp, "_manifest_urls", lambda: {})
    titles = [e["title"] for e in pp.build()]
    assert any("defence industrial base" in t for t in titles)
    assert any("benefits of AI" in t for t in titles)


def test_modified_date_from_page_footer_and_body_fallback():
    html = '<html><title>T | Site</title><body><h1>A</h1><p>Body text.</p><time property="dateModified">2026-11-05</time></body></html>'
    assert pp.modified_date(html) == "2026-11-05"
    assert pp.html_sections(html)[0][0:1] == ("A",)
    assert pp.page_title(html) == "T"


CHROME = """<html><body><nav>Menu</nav><main><h1 id="a">Fund</h1><p>From: Innovation, Science and Economic Development Canada</p>
<p>Real content about the fund.</p><h2>On this page</h2><ul><li>Key priorities</li></ul>
<h2 id="k">Key priorities</h2><p>Priority text.</p>
<div class="gc-pagedetails"><p>Page details noise</p></div>
<h2>Learn more</h2><p>Watch all videos</p><p>Date modified: 2026-11-05</p>
<h2>Related links</h2><p>Link text</p><h2>Latest news</h2><p>News item</p>
<h2>Did you find what you were looking for?</h2><p>YesNo If not, tell us why</p>
<h2>Avez-vous trouvé ce que vous cherchiez?</h2><p>OuiNon</p>
<h2>Sur cette page :</h2><p>Priorités</p><h2>Liens connexes</h2><p>Lien</p>
<aside><p>Aside noise</p></aside><div role="complementary"><p>Complementary noise</p></div>
<h2 id="q">Questions</h2><div><button type="submit">Expand all</button><button>Réduire tout</button></div>
<details><summary>1. What is it?</summary><p>An answer.</p></details>
</main></body></html>"""


def test_page_chrome_is_removed_in_english_and_french():
    secs = pp.html_sections(CHROME)
    text = " ".join(" ".join(s[2]) for s in secs)
    heads = [s[0] for s in secs]
    assert "Key priorities" in heads and "Fund" in heads
    for noise in ("From:", "Watch all videos", "Date modified", "YesNo", "OuiNon", "Link text", "News item",
                  "Page details noise", "Aside noise", "Complementary noise", "Priorités", "Lien", "Expand all",
                  "Réduire tout"):
        assert noise not in text, noise
    assert "Real content about the fund." in text and "Priority text." in text
    assert "1. What is it?" in text and "An answer." in text
    assert not any(h in heads for h in ("On this page", "Related links", "Latest news", "Sur cette page :"))


def test_short_sections_merge_until_two_hundred_words():
    secs = [("Intro", "i", ["a " * 80]), ("Second", "s", ["b " * 80]), ("Third", "t", ["c " * 80]),
            ("Fourth", "f", ["d " * 300])]
    out = pp.page_passages(secs)
    sizes = [len(o["text"].split()) for o in out]
    assert all(n <= 400 for n in sizes)
    assert out[0]["anchor"] == "i" and out[0]["heading"] == "Intro" and out[0]["last_heading"] == "Third"
    assert sizes[0] >= 200
    assert "Second" in out[0]["text"]          # later headings stay in the text; the first is the title


def test_tiny_tail_merges_back_or_is_dropped():
    out = pp.page_passages([("A", "a", ["w " * 396]), ("B", "b", ["x " * 5])])
    assert [len(o["text"].split()) for o in out] == [396]            # 396 + heading + 5 would exceed 400: tail dropped
    out = pp.page_passages([("A", "a", ["w " * 100]), ("B", "b", ["x " * 5])])
    assert len(out) == 1 and "x" in out[0]["text"]
