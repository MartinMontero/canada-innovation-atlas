"""Policy passages for the Ask corpus, from data/raw/policy/ (no network).

HTML pages are split by h1-h3 heading inside <main>; tables are kept whole with their caption, one line per
table. open.canada.ca package records give their EN/FR descriptions; StatCan WDS metadata gives each
table's title and footnotes. Budget sections are kept only when their heading is about innovation, science,
research or industry (owner-approved scope; applied to section headings because chapter titles are thematic). Writes data/processed/chat/policy.jsonl ("hash" is filled by
the TypeScript corpus build).

Usage:  .venv\\Scripts\\python -m pipeline.builders.policy_passages
"""
import json
import os
import re
import sys
from html import unescape
from html.parser import HTMLParser

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RAW = os.path.join(ROOT, "data", "raw", "policy")
OUT = os.path.join(ROOT, "data", "processed", "chat", "policy.jsonl")
BUDGET_KEEP = {"en": re.compile(r"innovat|science|research|industr|productiv|growth|technolog", re.I),
               "fr": re.compile(r"innovat|science|recherche|industri|productiv|croissance|technolog", re.I)}
LICENCE = {"ckan": "Open Government Licence - Canada", "statcan": "Statistics Canada Open Licence",
           "web": "Government of Canada terms and conditions (non-commercial reproduction with attribution)"}
SKIP = {"nav", "header", "footer", "script", "style", "aside"}   # not "form": ASP.NET pages wrap all content in one


class _Main(HTMLParser):
    def __init__(self, root_tag="main"):
        super().__init__(convert_charrefs=True)
        self.root_tag = root_tag
        self.in_main = 0
        self.skip = 0
        self.sections = []          # [heading, anchor, [paragraphs]]
        self.buf = []
        self.tag = None
        self.table = None           # list of cells, caption first
        self.has_main = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == self.root_tag:
            self.in_main += 1
            self.has_main = True
        if tag in SKIP:
            self.skip += 1
        if not self.in_main or self.skip:
            return
        if tag in ("h1", "h2", "h3"):
            self._flush()
            self.tag = tag
            self.sections.append(["", a.get("id") or "", []])
        elif tag == "table":
            self._flush()
            self.table = []
        elif tag in ("p", "li", "td", "th", "caption"):
            self._flush()

    def handle_endtag(self, tag):
        if tag in SKIP and self.skip:
            self.skip -= 1
        if tag == self.root_tag and self.in_main:
            self._flush()
            self.in_main -= 1
        if not self.in_main or self.skip:
            return
        if tag in ("h1", "h2", "h3") and self.sections:
            self.sections[-1][0] = " ".join("".join(self.buf).split())
            self.buf = []
            self.tag = None
        elif tag in ("p", "li"):
            self._flush()
        elif tag in ("td", "th", "caption") and self.table is not None:
            cell = " ".join("".join(self.buf).split())
            if cell:
                self.table.append(cell)
            self.buf = []
        elif tag == "table" and self.table is not None:
            if self.table and self.sections:
                self.sections[-1][2].append(" | ".join(self.table))
            self.table = None

    def handle_data(self, data):
        if self.in_main and not self.skip:
            self.buf.append(data)

    def _flush(self):
        text = " ".join("".join(self.buf).split())
        self.buf = []
        if text and self.sections and self.table is None and self.tag is None:
            self.sections[-1][2].append(text)


def html_sections(html):
    p = _Main("main")
    p.feed(html)
    if not p.has_main:                       # no <main>: treat <body> as the content root
        p = _Main("body")
        p.feed(html)
    return [(h, a, paras) for h, a, paras in p.sections if h or paras]


def modified_date(html):
    for name in ("dcterms.modified", "dcterms.date", "dcterms.issued"):
        m = re.search(r'name="' + re.escape(name) + r'"[^>]*?content="([^"]+)"', html)
        if m:
            return m.group(1)
    m = re.search(r'dateModified"?>\s*(\d{4}-\d{2}-\d{2})', html)   # "Date modified" footer of Canada.ca pages
    return m.group(1) if m else ""


def page_title(html, fallback=""):
    m = re.search(r"<title>(.*?)</title>", html, re.S | re.I)
    text = " ".join(unescape(m.group(1)).split()).split(" | ")[0] if m else ""
    return text or fallback


def chunk(paragraphs, min_words=200, max_words=400):
    out, cur, n = [], [], 0
    for p in paragraphs:
        words = p.split()
        while len(words) > max_words:                       # hard split a very long paragraph
            out.append(" ".join(words[:max_words]))
            words = words[max_words:]
        c = len(words)
        if n + c > max_words and n:
            out.append(" ".join(cur))
            cur, n = [], 0
        if c:
            cur.append(" ".join(words))
            n += c
        if n >= min_words and n >= max_words - 20:
            out.append(" ".join(cur))
            cur, n = [], 0
    if cur:
        out.append(" ".join(cur))
    return out


def keep_budget_chapter(title, lang):
    return bool(BUDGET_KEEP[lang].search(title))


def _entry(id_, lang, title, text, url, vintage, licence):
    return {"id": id_, "kind": "policy", "lang": lang, "title": title, "text": text, "url": url, "vintage": vintage,
            "region": None, "level": None, "measure": None, "layer": None, "status": None, "value": None,
            "licence": licence, "hash": ""}


def _manifest_urls():
    with open(os.path.join(ROOT, "data", "manifest.json"), encoding="utf-8") as fh:
        man = json.load(fh)
    return {os.path.normpath(os.path.join(ROOT, d["local_path"])): d.get("source_url") or d.get("url") or ""
            for d in man["datasets"] if d.get("local_path", "").startswith("data/raw/policy/")}


def build():
    urls = _manifest_urls()
    out = []
    for doc_id in sorted(os.listdir(RAW)) if os.path.isdir(RAW) else []:
        d = os.path.join(RAW, doc_id)
        for name in sorted(os.listdir(d)):
            path = os.path.normpath(os.path.join(d, name))
            if name == "package.json":
                with open(path, encoding="utf-8") as fh:
                    res = json.load(fh)["result"]
                for lang in ("en", "fr"):
                    notes = (res.get("notes_translated") or {}).get(lang) or ""
                    title = (res.get("title_translated") or {}).get(lang) or res.get("title", "")
                    page = f"https://open.canada.ca/data/{lang}/dataset/{res['id']}"
                    for i, text in enumerate(chunk([p for p in notes.split("\n") if p.strip()])):
                        out.append(_entry(f"policy:{doc_id}:description:{i}:{lang}", lang, title, text, page,
                                          res.get("metadata_modified", "")[:10], LICENCE["ckan"]))
            elif doc_id == "statcan" and name.endswith(".json"):
                with open(path, encoding="utf-8") as fh:
                    obj = json.load(fh)[0].get("object") or {}
                pid = str(obj.get("productId", name[:-5]))
                tid = f"{pid[:2]}-{pid[2:4]}-{pid[4:8]}-01"
                for lang, key in (("en", "En"), ("fr", "Fr")):
                    notes = [f.get(f"footnotes{key}", "") for f in obj.get("footnote", [])]
                    title = obj.get(f"cubeTitle{key}", tid)
                    url = f"https://www150.statcan.gc.ca/t1/tbl1/{lang}/tv.action?pid={pid}01"
                    for i, text in enumerate(chunk([n for n in notes if n.strip()])):
                        out.append(_entry(f"policy:statcan:{tid}:{i}:{lang}", lang, f"{tid} {title}", text, url,
                                          obj.get("releaseTime", "")[:10], LICENCE["statcan"]))
            elif name.endswith(".html"):
                with open(path, encoding="utf-8", errors="replace") as fh:
                    html = fh.read()
                lang = "fr" if name.startswith("fr-") else "en"
                secs = html_sections(html)
                title = page_title(html, secs[0][0] if secs else name)
                if doc_id == "budget2026" and "toc-tdm" in name:
                    continue
                url = urls.get(path, "")
                vintage = modified_date(html)
                for n, (heading, anchor, paras) in enumerate(secs):
                    # Budget chapters are titled by theme, not topic, so scope is applied per section heading.
                    if doc_id == "budget2026" and not keep_budget_chapter(heading, lang):
                        continue
                    if heading in ("", "PLACE TITLE HERE"):
                        heading = title
                    for i, text in enumerate(chunk(paras)):
                        out.append(_entry(f"policy:{doc_id}:{name[:-5]}:{n}:{i}", lang,
                                          f"{title} — {heading}" if heading != title else title,
                                          text, f"{url}#{anchor}" if anchor else url, vintage, LICENCE["web"]))
    return out


def main() -> int:
    entries = build()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        for e in sorted(entries, key=lambda x: x["id"]):
            fh.write(json.dumps(e, ensure_ascii=False) + "\n")
    print(f"policy passages: {len(entries)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
