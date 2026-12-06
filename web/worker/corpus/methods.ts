// Method passages: prose from the site guide (EN/FR, whitelisted from guide.ts), the caveats of
// displayed layers (EN, as written in layers.json) and docs/*.md split by "## " heading (EN).
// No figures are added here. Passages are 200-400-word prose with a heading path as title.
import { ABOUT, CHAIN, GUIDE, NUMBERS, READ, REACH, STAGES4, YIELDS } from "../../src/guide";
import type { Layers } from "../../src/types";
import { chunkWords, slug } from "./chunk";
import { ATLAS_LICENCE, type CorpusEntry, hashEntry } from "./entry";

// The site has no route or anchor for the guide or the layers, so passages link to the site root.
const SITE_URL = "./";
// The site does not serve docs/*.md (final review C1), so doc passages link to the file in the public repository, as
// recorded in docs/HANDOFF_KIMI_3D.md ("Public repo: https://github.com/MartinMontero/canada-innovation-atlas", branch main).
const REPO_BLOB = "https://github.com/MartinMontero/canada-innovation-atlas/blob/main/";
/** GitHub's heading anchor: lower case, punctuation other than "-" and "_" dropped, each space a "-". */
const ghAnchor = (heading: string) => heading.trim().toLowerCase().replace(/[^\p{L}\p{N} _-]/gu, "").replace(/ /g, "-");
const SEP = " › ";
type Lang = "en" | "fr";
type T = { en: string; fr: string };

function entry(id: string, lang: Lang, title: string, text: string, url: string): CorpusEntry {
  const e: Omit<CorpusEntry, "hash"> = { id, kind: "method", lang, title, text, url, vintage: "", region: null, level: null,
    measure: null, layer: null, status: null, value: null, licence: ATLAS_LICENCE };
  return { ...e, hash: hashEntry(e) };
}

const stageName = (id: string, lang: Lang) => STAGES4.find((s) => s.id === id)?.long[lang] ?? id;

interface GuideSection { key: string; heading: T; paras: (lang: Lang) => string[] }

// Included: prose fields only. Excluded (see task-3 fix report): UI labels and buttons, STAGES4 one-word
// labels, link/linkLabel, template strings with {placeholders}, the credit line.
function guideSections(): GuideSection[] {
  const fieldGuide = (suffix: T): T => ({ en: `${GUIDE.title.en}${SEP}${suffix.en}`, fr: `${GUIDE.title.fr}${SEP}${suffix.fr}` });
  const sections: GuideSection[] = [
    { key: "about", heading: { en: ABOUT.title.en, fr: ABOUT.title.fr },
      paras: (l) => [ABOUT.lead[l], ABOUT.stages[l], ...ABOUT.more.map((m) => m[l])] },
    { key: "chain", heading: fieldGuide(GUIDE.tabs.chain),
      paras: (l) => [GUIDE.subtitle[l], CHAIN.question[l], CHAIN.how[l], `${CHAIN.strong[l]}.`, `${CHAIN.break[l]}.`,
        ...Object.entries(CHAIN.stageWhat).map(([id, t]) => `${stageName(id, l)}: ${t[l]}`),
        ...CHAIN.diagnoses.map((d) => `${d.id}. ${d.rule[l]} ${d.ground[l]} ${d.ask[l]}`)] },
    { key: "reach", heading: fieldGuide(GUIDE.tabs.reach),
      paras: (l) => [REACH.question[l], `${REACH.base[l]}.`, `${REACH.reachDef[l]}.`,
        ...REACH.categories.map((c) => `${c.id}. ${c.rule[l]} ${c.ground[l]} ${c.ask[l]}`)] },
    { key: "yields", heading: fieldGuide(GUIDE.tabs.yields),
      paras: (l) => [YIELDS.question[l], YIELDS.rule[l], YIELDS.extra[l]] },
    { key: "read", heading: fieldGuide(GUIDE.tabs.read),
      paras: (l) => [READ.percentile[l], READ.est[l], READ.na[l], READ.blocked[l], READ.dagger[l], READ.insets[l],
        ...READ.steps.map((s) => `${s[l][0]}. ${s[l][1]}`)] },
  ];
  for (const item of NUMBERS.items) {
    sections.push({ key: `numbers-${item.id}`,
      heading: { en: `${GUIDE.title.en}${SEP}${NUMBERS.title.en}${SEP}${item.title.en}`, fr: `${GUIDE.title.fr}${SEP}${NUMBERS.title.fr}${SEP}${item.title.fr}` },
      paras: (l) => [item.body[l]] });
  }
  return sections;
}

/** Plain prose from a markdown doc: no fenced code, no link targets, no bare URLs. */
function cleanMarkdown(md: string): string {
  return md.replace(/^(```|~~~)[^\n]*\n[\s\S]*?^\1[^\n]*$/gm, "")
    .replace(/\[([^\]]*)\]\([^)]*\)/g, "$1")
    .replace(/https?:\/\/\S+/g, "");
}

export function buildMethods(opts: { layers: Layers; docs: { path: string; markdown: string }[] }): CorpusEntry[] {
  const out: CorpusEntry[] = [];
  for (const s of guideSections()) {
    for (const lang of ["en", "fr"] as const) {
      chunkWords(s.paras(lang)).forEach((text, i) =>
        out.push(entry(`method:guide:${s.key}:${i}:${lang}`, lang, s.heading[lang], text, SITE_URL)));
    }
  }
  for (const [id, layer] of Object.entries(opts.layers)) {
    if (!layer.display || !layer.caveats?.length) continue;
    chunkWords(layer.caveats).forEach((text, i) =>
      out.push(entry(`method:caveat:${id}:${i}:en`, "en", `Caveats${SEP}${id}`, text, SITE_URL)));
  }
  for (const doc of opts.docs) {
    const sections = cleanMarkdown(doc.markdown).split(/^## /m);
    const intro = sections.shift() ?? "";
    const named: [string, string, string][] = [["intro", "", intro.replace(/^# .*$/m, "")], ...sections.map((s) => {
      const nl = s.indexOf("\n");
      const heading = (nl < 0 ? s : s.slice(0, nl)).trim();
      return [slug(heading) || "section", heading, nl < 0 ? "" : s.slice(nl + 1)] as [string, string, string];
    })];
    const seen = new Map<string, number>();
    for (const [base, heading, body] of named) {
      const n = (seen.get(base) ?? 0) + 1;
      seen.set(base, n);
      const anchor = n === 1 ? base : `${base}-${n}`;
      const paras = body.split(/\n\s*\n/).map((p) => p.replace(/\s+/g, " ").trim()).filter(Boolean);
      if (!paras.length) continue;
      const isIntro = base === "intro" && n === 1 && heading === "";
      chunkWords(paras).forEach((text, i) =>
        out.push(entry(`method:${doc.path}:${anchor}:${i}:en`, "en", isIntro ? doc.path : `${doc.path}${SEP}${heading || anchor}`, text,
          isIntro ? `${REPO_BLOB}${doc.path}` : `${REPO_BLOB}${doc.path}#${ghAnchor(heading) || anchor}`)));
    }
  }
  return out;
}
