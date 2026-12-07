import { BIOME_COLORS, NO_DATA, NO_DEALS, RAMP, mute, quantiles } from "./colors";
import { BIOME_LABELS, METRIC_LABELS, OUTCOMES, colon, num, decimalsFor, t } from "./i18n";
import type { Bundle, Lang, LensId } from "./types";

export interface LegendItem {
  color: string;
  label: string;
}

export interface LensStyle {
  colorOf: (cma: string | null, pr: string, biome: number) => string;
  legend: (lang: Lang) => LegendItem[];
  metric: string | null;
  level: "cma" | "pr" | null;
}

// Context hexes (outside the measured places) fade toward the dark map ground so the data colours stand out.
const MUTE_TOWARD = "#1d3440";

export function buildLens(bundle: Bundle, lens: LensId): LensStyle {
  const order = bundle.grid.meta.biome_order ?? [];
  const biomeColor = (b: number) => BIOME_COLORS[order[b] ?? ""] ?? NO_DATA;
  const muted = (b: number) => mute(biomeColor(b), MUTE_TOWARD, 0.72);

  if (lens === "science") {
    // Distinct research works per 100k (2021-25). Classes come from the 41 CMAs; CAs with a measured
    // value use the same classes; areas with no research institutions are "no data" (N/A, never 0).
    const metric = "science_works_per_100k";
    const byId = new Map(bundle.regions.cma.map((c) => [c.id, c]));
    const vals = bundle.regions.cma
      .filter((c) => c.cmatype === "B" && c.metrics[metric]?.status === "ok")
      .map((c) => c.metrics[metric]?.value as number);
    const q = quantiles(vals);
    return {
      metric,
      level: "cma",
      colorOf: (cma, _pr, b) => {
        if (!cma) return muted(b);
        const m = byId.get(cma)?.metrics[metric];
        if (!m || m.status !== "ok" || typeof m.value !== "number") return NO_DATA;
        return RAMP[q.classOf(m.value)] ?? NO_DATA;
      },
      legend: (lang) => [
        ...rampLegend(q.breaks, metric, lang),
        { color: NO_DATA, label: t("noData", lang) },
        { color: muted(0), label: t("outsideCma", lang) },
      ],
    };
  }

  if (lens === "economy_gdp" || lens === "business_density") {
    const metric = lens === "economy_gdp" ? "gdp_per_capita" : "business_locations_per_1k";
    const byId = new Map(bundle.regions.cma.map((c) => [c.id, c]));
    const vals = bundle.regions.cma
      .filter((c) => c.cmatype === "B" && c.metrics[metric]?.status === "ok")
      .map((c) => c.metrics[metric]?.value as number);
    const q = quantiles(vals);
    return {
      metric,
      level: "cma",
      colorOf: (cma, _pr, b) => {
        if (!cma) return muted(b);
        const c = byId.get(cma);
        if (!c) return muted(b);
        if (c.cmatype !== "B") return NO_DATA;
        const m = c.metrics[metric];
        if (!m || m.status !== "ok" || typeof m.value !== "number") return NO_DATA;
        return RAMP[q.classOf(m.value)] ?? NO_DATA;
      },
      legend: (lang) => [
        ...rampLegend(q.breaks, metric, lang),
        { color: NO_DATA, label: lens === "economy_gdp" ? t("caEstimated", lang) : t("noData", lang) },
        { color: muted(0), label: t("outsideCma", lang) },
      ],
    };
  }

  if (lens === "venture_capital") {
    const byId = new Map(bundle.regions.pr.map((p) => [p.id, p]));
    const vals = bundle.regions.pr
      .filter((p) => p.metrics.vc_deals?.value && p.metrics.vc_per_capita?.status === "ok")
      .map((p) => p.metrics.vc_per_capita?.value as number);
    const q = quantiles(vals, Math.min(RAMP.length, vals.length));
    const ramp = RAMP.slice(RAMP.length - (q.breaks.length + 1));
    return {
      metric: "vc_per_capita",
      level: "pr",
      colorOf: (_cma, pr) => {
        const p = byId.get(pr);
        if (!p) return NO_DATA;
        if (!p.metrics.vc_deals?.value) return NO_DEALS;
        const v = p.metrics.vc_per_capita?.value;
        return typeof v === "number" ? ramp[q.classOf(v)] ?? NO_DATA : NO_DATA;
      },
      legend: (lang) => [...rampLegend(q.breaks, "vc_per_capita", lang, ramp), { color: NO_DEALS, label: t("noDeals", lang) }],
    };
  }

  const measure = MEASURE_LENSES[lens];
  if (measure) {
    // One measure per CMA/CA: five equal-sized classes from the 41 CMAs; CAs with a measured value use the
    // same classes; places with no value are grey (N/A, never 0); land outside every CMA/CA stays muted.
    const metric = measure;
    const byId = new Map(bundle.regions.cma.map((c) => [c.id, c]));
    const vals = bundle.regions.cma
      .filter((c) => c.cmatype === "B" && c.metrics[metric]?.status === "ok")
      .map((c) => c.metrics[metric]?.value as number);
    const q = quantiles(vals);
    return {
      metric,
      level: "cma",
      colorOf: (cma, _pr, b) => {
        if (!cma) return muted(b);
        const m = byId.get(cma)?.metrics[metric];
        if (!m || m.status !== "ok" || typeof m.value !== "number") return NO_DATA;
        return RAMP[q.classOf(m.value)] ?? NO_DATA;
      },
      legend: (lang) => [
        ...rampLegend(q.breaks, metric, lang),
        { color: NO_DATA, label: t("noData", lang) },
        { color: muted(0), label: t("outsideCma", lang) },
      ],
    };
  }

  if (lens === "innovation_chain") {
    // Track 1 diagnosis per CMA (scores.json). Categories, not a ranking: Okabe-Ito colours (colourblind-safe).
    const byId = new Map(bundle.scores.cma.regions.map((r) => [r.id, r.track1.outcome.label]));
    return {
      metric: null,
      level: "cma",
      colorOf: (cma, _pr, b) => {
        if (!cma) return muted(b);
        const label = byId.get(cma);
        return label ? OUTCOME_COLORS[label] ?? NO_DATA : NO_DATA;
      },
      legend: (lang) => [
        ...Object.entries(OUTCOME_COLORS).map(([k, color]) => ({ color, label: OUTCOMES[k]?.[lang] ?? k })),
        { color: NO_DATA, label: OUTCOMES["not computable"]?.[lang] ?? "Not computable" },
        { color: muted(0), label: t("outsideCma", lang) },
      ],
    };
  }

  // Terrain (and the fallback for any lens that may not display yet).
  return {
    metric: null,
    level: null,
    colorOf: (_cma, _pr, b) => biomeColor(b),
    legend: (lang) => order.map((b) => ({ color: BIOME_COLORS[b] ?? NO_DATA, label: BIOME_LABELS[b]?.[lang] ?? b })),
  };
}

/** Lenses that colour CMAs/CAs by one metric from regions.json. */
const MEASURE_LENSES: Partial<Record<LensId, string>> = {
  stem_workforce: "stem_share_pct",
  research_chairs: "research_chairs_per_100k",
  ai_talent: "ai_chairs_per_100k",
  tech_funding: "tech_funding_per_capita",
  patents_ip: "patents_per_100k",
  intl_patents: "pct_patents_per_100k",
  federal_reach: "federal_reach",
};

/** Track 1 diagnoses (score_pipeline.py labels) -> Okabe-Ito colours. */
export const OUTCOME_COLORS: Record<string, string> = {
  "Chain works": "#009e73",
  "Science ahead of startups": "#e69f00",
  "Patents leaking abroad": "#d55e00",
  "Startups ahead of scaleups": "#cc79a7",
  "Growth ahead of research": "#56b4e9",
  "Low across stages / No clear break": "#f0e442",
};

function rampLegend(breaks: number[], metric: string, lang: Lang, ramp = RAMP): LegendItem[] {
  const d = decimalsFor(metric);
  const label = METRIC_LABELS[metric]?.[lang] ?? metric;
  const items: LegendItem[] = [];
  for (let i = 0; i <= breaks.length; i++) {
    const lo = i === 0 ? null : breaks[i - 1];
    const hi = i < breaks.length ? breaks[i] : null;
    const range = lo === null || lo === undefined
      ? `< ${num(hi ?? 0, lang, d)}`
      : hi === null || hi === undefined
        ? `≥ ${num(lo, lang, d)}`
        : `${num(lo, lang, d)} – ${num(hi, lang, d)}`;
    items.push({ color: ramp[i] ?? NO_DATA, label: i === 0 ? `${label}${colon(lang)} ${range}` : range });
  }
  return items;
}
