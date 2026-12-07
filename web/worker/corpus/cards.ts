// Fact cards: one per region, displayed metric and language, worded with the site's own labels and
// number formatting (formatMetric), so every figure a card holds is exactly what the map shows.
import { METRIC_LABELS, OUTCOMES, STAGES, colon, formatMetric, num, period, provinceName, regionName, t } from "../../src/i18n";
import { METRIC_LAYER, metricShown, shownKeys } from "../../src/shown";
import type { Bundle, CmaRegion, ErRegion, Lang, MetricRecord, PrRegion } from "../../src/types";
import { ATLAS_LICENCE, type CorpusEntry, hashEntry } from "./entry";

export type CardInput = Pick<Bundle, "regions" | "scores" | "layers">;
const LANGS: Lang[] = ["en", "fr"];
const URL_REGIONS = "data/regions.json";
const URL_SCORES = "data/scores.json";

const W = {
  source: { en: "Source", fr: "Source" },
  estimate: { en: "This value is an estimate (≈).", fr: "Cette valeur est une estimation (≈)." },
  note: { en: "Note", fr: "Note (en anglais)" },
} as const;

const colonOf = colon;
function cmaPlace(c: CmaRegion, prById: Map<string, PrRegion>, lang: Lang): string {
  return `${c.name} (${t(c.cmatype === "B" ? "cma" : "ca", lang)}, ${c.pruids.map((p) => provinceName(prById.get(p), lang)).join(" / ")})`;
}
function erPlace(e: ErRegion, prById: Map<string, PrRegion>, lang: Lang): string {
  return `${regionName(e.name, lang)} (${t("er", lang)}, ${provinceName(prById.get(e.pruids[0] ?? ""), lang)})`;
}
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
      const place = cmaPlace(c, prById, lang);
      for (const k of shownKeys("cma").filter(keep)) out.push(metricCard(place, "cma", c.id, k, c.metrics[k], lang, layerFor(k)));
    }
    for (const e of b.regions.er) {
      const place = erPlace(e, prById, lang);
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

// The chain card mirrors Inspector.tsx Chain() exactly: stage scores (science shown as "pending" while the
// science layer is hidden, null as "not available") and the diagnosis. Chain() renders for ERs and for
// census metropolitan areas proper (type B) only, so census agglomerations get no chain card.
const STAGE_ORDER = ["science", "patents", "startups", "scaleup"] as const;

function chainCards(b: CardInput, lang: Lang, prById: Map<string, PrRegion>): CorpusEntry[] {
  const out: CorpusEntry[] = [];
  const scienceShown = !!b.layers.science?.display;
  const names = new Map<string, string>();
  for (const c of b.regions.cma) if (c.cmatype === "B") names.set(c.id, cmaPlace(c, prById, lang));
  for (const e of b.regions.er) names.set(e.id, erPlace(e, prById, lang));
  for (const level of ["cma", "er"] as const) {
    for (const s of b.scores[level].regions) {
      const place = names.get(s.id);
      if (!place) continue;
      const stages = STAGE_ORDER.map((st) => {
        const sc = s.stages[st].score;
        const hidden = st === "science" && !scienceShown;
        const v = hidden ? t("pending", lang) : sc === null ? t("notAvailable", lang) : num(sc, lang);
        return `${STAGES[st]?.[lang] ?? st}${colon(lang)} ${v}`;
      });
      const o = s.track1.outcome;
      const diagnosis = o.label === "not computable"
        ? `${t("notComputable", lang)} ${(o.missing_stages ?? []).map((m) => STAGES[m]?.[lang] ?? m).join(", ")}`
        : OUTCOMES[o.label]?.[lang] ?? o.label;
      const text = `${place}. ${t("chain", lang)}. ${t("stageScores", lang)}${colon(lang)} ${stages.join("; ")}. ${t("outcome", lang)}${colon(lang)} ${diagnosis}.`;
      const e: Omit<CorpusEntry, "hash"> = {
        id: `card:${level}:${s.id}:chain:${lang}`, kind: "card", lang, title: `${place} — ${t("chain", lang)}`,
        text, url: URL_SCORES, vintage: "", region: s.id, level, measure: "chain",
        layer: "innovation_chain", status: o.label === "not computable" ? "na" : "ok", value: null,
        licence: ATLAS_LICENCE,
      };
      out.push({ ...e, hash: hashEntry(e) });
    }
  }
  return out;
}
