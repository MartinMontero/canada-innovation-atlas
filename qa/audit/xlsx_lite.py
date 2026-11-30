"""Minimal stdlib XLSX reader (openpyxl is not installed). Yields rows of strings from the first worksheet."""
import re, zipfile
import xml.etree.ElementTree as ET
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"

def _col(ref):
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1

def sheets(path):
    z = zipfile.ZipFile(path)
    return [n for n in z.namelist() if n.startswith("xl/worksheets/sheet")]

def rows(path, sheet=None):
    z = zipfile.ZipFile(path)
    ss = []
    if "xl/sharedStrings.xml" in z.namelist():
        for _, el in ET.iterparse(z.open("xl/sharedStrings.xml")):
            if el.tag == NS + "si":
                ss.append("".join(t.text or "" for t in el.iter(NS + "t")))
                el.clear()
    sheet = sheet or sorted(sheets(path))[0]
    for _, el in ET.iterparse(z.open(sheet)):
        if el.tag == NS + "row":
            out = {}
            for c in el.findall(NS + "c"):
                v = c.find(NS + "v"); t = c.get("t")
                if t == "inlineStr":
                    val = "".join(x.text or "" for x in c.iter(NS + "t"))
                elif v is None:
                    val = ""
                elif t == "s":
                    val = ss[int(v.text)]
                else:
                    val = v.text
                out[_col(c.get("r"))] = val
            yield [out.get(i, "") for i in range(max(out) + 1)] if out else []
            el.clear()
