// Method passages: the site guide (EN/FR, from guide.ts), the caveats of displayed layers (EN, as
// written in layers.json) and docs/*.md split by "## " heading (EN). No figures are added here.
import * as GUIDE from "../../src/guide";
import type { Layers } from "../../src/types";
import { chunkWords, slug } from "./chunk";
import { ATLAS_LICENCE, type CorpusEntry, hashEntry } from "./entry";

type Leaf = { en: string; fr: string };
const isLeaf = (v: unknown): v is Leaf =>
  typeof v === "object" && v !== null && typeof (v as Leaf).en === "string" && typeof (v as Leaf).fr === "string";

function leaves(v: unknown, acc: Leaf[] = []): Leaf[] {
  if (isLeaf(v)) acc.push(v);
  else if (Array.isArray(v)) v.forEach((x) => leaves(x, acc));
  else if (typeof v === "object" && v !== null) Object.values(v).forEach((x) => leaves(x, acc));
  return acc;
}

function entry(id: string, lang: "en" | "fr", title: string, text: string, url: string): CorpusEntry {
  const e: Omit<CorpusEntry, "hash"> = { id, kind: "method", lang, title, text, url, vintage: "", region: null, level: null,
    measure: null, layer: null, status: null, value: null, licence: ATLAS_LICENCE };
  return { ...e, hash: hashEntry(e) };
}

export function buildMethods(opts: { layers: Layers; docs: { path: string; markdown: string }[] }): CorpusEntry[] {
  const out: CorpusEntry[] = [];
  for (const [name, value] of Object.entries(GUIDE)) {
    const ls = leaves(value);
    if (!ls.length) continue;
    for (const lang of ["en", "fr"] as const) {
      chunkWords(ls.map((l) => l[lang])).forEach((text, i) =>
        out.push(entry(`method:guide:${slug(name)}:${i}:${lang}`, lang, lang === "en" ? `Field guide: ${name}` : `Guide pratique : ${name}`,
          text, "index.html")));
    }
  }
  for (const [id, layer] of Object.entries(opts.layers)) {
    if (!layer.display || !layer.caveats?.length) continue;
    chunkWords(layer.caveats).forEach((text, i) =>
      out.push(entry(`method:caveat:${id}:${i}:en`, "en", `Caveats: ${id}`, text, "data/layers.json")));
  }
  for (const doc of opts.docs) {
    const sections = doc.markdown.split(/^## /m);
    const intro = sections.shift() ?? "";
    const named: [string, string][] = [["intro", intro.replace(/^# .*$/m, "")], ...sections.map((s) => {
      const nl = s.indexOf("\n");
      return [s.slice(0, nl).trim(), s.slice(nl + 1)] as [string, string];
    })];
    for (const [heading, body] of named) {
      const paras = body.split(/\n\s*\n/).map((p) => p.replace(/\s+/g, " ").trim()).filter(Boolean);
      if (!paras.length) continue;
      const anchor = heading === "intro" ? "" : slug(heading);
      chunkWords(paras).forEach((text, i) =>
        out.push(entry(`method:${doc.path}:${anchor || "intro"}:${i}:en`, "en", `${doc.path} — ${heading}`, text,
          anchor ? `${doc.path}#${anchor}` : doc.path)));
    }
  }
  return out;
}
