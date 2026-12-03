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
# Budget 2026 scope (spec 5.3): only sections about innovation, science, research, commercialisation or SR&ED.
# Chapter titles are thematic, so scope is an explicit allowlist of section headings (EN and FR), compared after
# normalising apostrophes. Anything not listed is out of scope.
BUDGET_ALLOW = {
    "Rewarding innovation by helping Canadian ideas and talent succeed",
    "Helping Canadian innovators scale at home",
    "Boosting innovation and commercialisation",
    "Scientific Research and Experimental Development Tax Incentive Program",
    "Récompenser l'innovation au Canada en conduisant les idées et les talents au succès",
    "Aider les innovateurs canadiens à prendre de l'expansion au pays",
    "Favoriser l'innovation et la commercialisation",
    "Programme d'encouragements fiscaux pour la recherche scientifique et le développement expérimental",
}
# Page furniture, not policy content (EN + FR): headings dropped with their section, paragraphs dropped alone.
CHROME_HEADING = re.compile(
    r"^(did you find what you were looking for|avez-vous trouvé ce que vous cherchiez|on this page|sur cette page|"
    r"related links|liens connexes|related information|information connexe|related documents|documents connexes|"
    r"date modified|date de modification|report a problem.*|signaler un problème.*|share this page|partager cette page|"
    r"page details|détails de la page|rétroaction de la page|page feedback|latest news|dernières nouvelles|"
    r"services and information|services et information|.*powered by innovation canada|.*alimentées? par innovation canada|"
    r"un programme d'innovation canada)\s*[?:]?$", re.I)
CHROME_PARA = re.compile(
    r"^((from|de)\s*:|date modified\s*:|date de modification\s*:|watch all videos$|regarder toutes les vidéos$|"
    r"regardez les vidéos$|share this page|partager cette page)", re.I)
CHROME_ATTR = ("gc-pagedetails", "pagedetails", "feedback")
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
        self.cut_tag = None         # element being skipped by role/class (nav, complementary, page details, feedback)
        self.cut_depth = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if self.cut_tag:
            if tag == self.cut_tag:
                self.cut_depth += 1
            return
        marker = f"{a.get('class') or ''} {a.get('id') or ''}".lower()
        if self.in_main and tag not in ("br", "img", "input", "hr", "meta", "link") and (
                a.get("role") in ("navigation", "complementary") or any(m in marker for m in CHROME_ATTR)):
            self._flush()
            self.cut_tag, self.cut_depth = tag, 1
            return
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
        if self.cut_tag:
            if tag == self.cut_tag:
                self.cut_depth -= 1
                if self.cut_depth == 0:
                    self.cut_tag = None
            return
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
        if self.in_main and not self.skip and not self.cut_tag:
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
    out = []
    for h, a, paras in p.sections:
        if CHROME_HEADING.match(_norm(h)):
            continue
        paras = [x for x in paras if not CHROME_PARA.match(x.strip())]
        if h or paras:
            out.append((h, a, paras))
    return out


def _norm(text):
    return " ".join(text.replace("\u2019", "'").split())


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
    if len(out) > 1 and len(out[-1].split()) < 20:          # a tiny tail joins the previous passage or is dropped
        tail = out.pop()
        if len(out[-1].split()) + len(tail.split()) <= max_words:
            out[-1] += " " + tail
    return out


def page_passages(sections, min_words=200, max_words=400):
    """Greedy-merge consecutive sections of one page into 200-400 word passages.

    Returns dicts (heading, anchor, last_heading, text) where heading/anchor belong to the first section in the
    passage; later section headings stay in the text. Tables are single paragraphs and are not split unless they
    exceed max_words. A tail under min_words joins the previous passage if the result fits; a tail under
    20 words that cannot join is dropped.
    """
    units = []                                   # (heading, anchor, text, words, starts_section)
    for heading, anchor, paras in sections:
        first = True
        for para in paras:
            words = para.split()
            while words:
                piece, words = words[:max_words - 1], words[max_words - 1:]
                units.append((heading, anchor, " ".join(piece), len(piece), first))
                first = False
    out, buf, n = [], [], 0

    def flush():
        nonlocal buf, n
        if not buf:
            return
        lines = []
        for i, (h, _a, text, _w, starts) in enumerate(buf):
            if starts and i > 0 and h:
                lines.append(h)
            lines.append(text)
        out.append({"heading": buf[0][0], "anchor": buf[0][1], "last_heading": buf[-1][0],
                    "text": "\n".join(lines), "words": n})
        buf, n = [], 0

    for u in units:
        cost = u[3] + (len(u[0].split()) if u[4] and buf and u[0] else 0)
        if buf and (n + cost > max_words or (u[4] and n >= min_words)):
            flush()
            cost = u[3]
        buf.append(u)
        n += cost
    flush()
    if len(out) > 1 and out[-1]["words"] < min_words:
        last, prev = out[-1], out[-2]
        head = last["heading"] if last["heading"] else ""
        extra = last["words"] + len(head.split())
        if prev["words"] + extra <= max_words:
            prev["text"] += "\n" + (head + "\n" if head and head != prev["last_heading"] else "") + last["text"]
            prev["words"] += extra
            prev["last_heading"] = last["last_heading"]
            out.pop()
    if out and out[-1]["words"] < 20 and len(out) > 1:
        out.pop()
    return out


def keep_budget_chapter(title, lang):
    return _norm(title) in {_norm(x) for x in BUDGET_ALLOW}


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
                runs, run = [], []
                for sec in secs:
                    # Budget scope is an allowlist of section headings; an excluded section breaks the run so
                    # passages never span content that is out of scope.
                    if doc_id == "budget2026" and not keep_budget_chapter(sec[0], lang):
                        runs.append(run)
                        run = []
                    else:
                        run.append(sec)
                runs.append(run)
                ordinal = 0
                for run in runs:
                    for p in page_passages([(h or title, a, paras) for h, a, paras in run]):
                        heading = p["heading"]
                        full = title if heading == title else f"{title} › {heading}"
                        if p["last_heading"] not in (heading, title):
                            full += f" … {p['last_heading']}"
                        out.append(_entry(f"policy:{doc_id}:{name[:-5]}:{ordinal}", lang, full, p["text"],
                                          f"{url}#{p['anchor']}" if p["anchor"] else url, vintage, LICENCE["web"]))
                        ordinal += 1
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
