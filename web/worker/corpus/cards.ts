// Fact cards: one per region, displayed metric and language, worded with the site's own labels and
// number formatting (formatMetric), so every figure a card holds is exactly what the map shows.
import { METRIC_LABELS, OUTCOMES, STAGES, formatMetric, period, provinceName, regionName, t } from "../../src/i18n";
import { METRIC_LAYER, metricShown, shownKeys } from "../../src/shown";
import type { Bundle, Lang, MetricRecord, PrRegion } from "../../src/types";
import { ATLAS_LICENCE, type CorpusEntry, hashEntry } from "./entry";

export type CardInput = Pick<Bundle, "regions" | "scores" | "layers">;
const LANGS: Lang[] = ["en", "fr"];
const URL_REGIONS = "data/regions.json";
const URL_SCORES = "data/scores.json";

const W = {
  source: { en: "Source", fr: "Source" },
  estimate: { en: "This value is an estimate (≈).", fr: "Cette valeur est une estimation (≈)." },
  note: { en: "Note", fr: "Note (en anglais)" },
  chain: { en: "Where the chain breaks", fr: "Où la chaîne se brise" },
  breaks: { en: "Largest drop between stages", fr: "Plus forte baisse entre les étapes" },
  leak: { en: "Patent leakage warning is on.", fr: "L'alerte de fuite des brevets est active." },
} as const;

function colonOf(lang: Lang): string { return lang === "fr" ? " :" : ":"; }
function layerFor(k: string): string | null { return METRIC_LAYER[k] ?? null; }

function metricCard(place: string, level: "cma" | "er" | "pr", id: string, key: string, m: MetricRecord | undefined,
                    lang: Lang, layer: string | null): CorpusEntry {
  const label = METRIC_LABELS[key]?.[lang] ?? key;
  const shown = formatMetric(key, m, lang);
  const per = m?.year ? ` (${period(m.year, lang)})` : "";
  const parts = [`${place}. ${label}${colonOf(lang)} ${shown}${per}.`];
  if (m?.source) parts.push(`${W.source[lang]}${colonOf(lang)} ${m.source}.`);
  if (m?.status === "estimated") parts.push(W.estimate[lang]);
  if (m?.note) parts.push(`${W.note[lang]}${colonOf(lang)} ${m.note}`);
  const status = m ? m.status : "na";
  const numeric = (status === "ok" || status === "estimated") && typeof m?.value === "number" ? m.value : null;
  const e: Omit<CorpusEntry, "hash"> = {
    id: `card:${level}:${id}:${key}:${lang}`, kind: "card", lang, title: `${place} — ${label}`, text: parts.join(" "),
    url: URL_REGIONS, vintage: m?.year ?? "", region: id, level, measure: key, layer, status, value: numeric,
    licence: ATLAS_LICENCE,
  };
  return { ...e, hash: hashEntry(e) };
}

export function buildCards(b: CardInput): CorpusEntry[] {
  const out: CorpusEntry[] = [];
  const prById = new Map<string, PrRegion>(b.regions.pr.map((p) => [p.id, p]));
  const keep = (k: string) => metricShown(b.layers, k);
  for (const lang of LANGS) {
    for (const c of b.regions.cma) {
      const place = `${c.name} (${t(c.cmatype === "B" ? "cma" : "ca", lang)}, ${c.pruids.map((p) => provinceName(prById.get(p), lang)).join(" / ")})`;
      for (const k of shownKeys("cma").filter(keep)) out.push(metricCard(place, "cma", c.id, k, c.metrics[k], lang, layerFor(k)));
    }
    for (const e of b.regions.er) {
      const place = `${regionName(e.name, lang)} (${t("er", lang)}, ${provinceName(prById.get(e.pruids[0] ?? ""), lang)})`;
      for (const k of shownKeys("er").filter(keep)) out.push(metricCard(place, "er", e.id, k, e.metrics[k], lang, layerFor(k)));
    }
    for (const p of b.regions.pr) {
      const place = provinceName(p, lang);
      for (const k of shownKeys("pr").filter(keep)) out.push(metricCard(place, "pr", p.id, k, p.metrics[k], lang, layerFor(k)));
    }
    if (b.layers.innovation_chain?.display) out.push(...chainCards(b, lang, prById));
  }
  return out;
}

function chainCards(b: CardInput, lang: Lang, prById: Map<string, PrRegion>): CorpusEntry[] {
  const out: CorpusEntry[] = [];
  const names = new Map<string, string>([
    ...b.regions.cma.map((c) => [c.id, `${c.name} (${t(c.cmatype === "B" ? "cma" : "ca", lang)})`] as [string, string]),
    ...b.regions.er.map((e) => [e.id, `${regionName(e.name, lang)} (${t("er", lang)}, ${provinceName(prById.get(e.pruids[0] ?? ""), lang)})`] as [string, string]),
  ]);
  for (const level of ["cma", "er"] as const) {
    for (const s of b.scores[level].regions) {
      const place = names.get(s.id) ?? s.name;
      const outcome = OUTCOMES[s.track1.outcome.label]?.[lang] ?? s.track1.outcome.label;
      const parts = [`${place}. ${W.chain[lang]}${colonOf(lang)} ${outcome}.`];
      const br = s.track1.breaks[0];
      if (br) parts.push(`${W.breaks[lang]}${colonOf(lang)} ${STAGES[br.from]?.[lang] ?? br.from} → ${STAGES[br.to]?.[lang] ?? br.to}.`);
      if (s.track1.ip_leakage_warning) parts.push(W.leak[lang]);
      const e: Omit<CorpusEntry, "hash"> = {
        id: `card:${level}:${s.id}:chain:${lang}`, kind: "card", lang, title: `${place} — ${W.chain[lang]}`,
        text: parts.join(" "), url: URL_SCORES, vintage: "", region: s.id, level, measure: "chain",
        layer: "innovation_chain", status: s.track1.outcome.label === "not computable" ? "na" : "ok", value: null,
        licence: ATLAS_LICENCE,
      };
      out.push({ ...e, hash: hashEntry(e) });
    }
  }
  return out;
}
