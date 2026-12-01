import { BIOME_COLORS, NO_DATA, NO_DEALS, RAMP, mute, quantiles } from "./colors";
import { BIOME_LABELS, METRIC_LABELS, colon, num, decimalsFor, t } from "./i18n";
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

  // Terrain (and the fallback for any lens that may not display yet).
  return {
    metric: null,
    level: null,
    colorOf: (_cma, _pr, b) => biomeColor(b),
    legend: (lang) => order.map((b) => ({ color: BIOME_COLORS[b] ?? NO_DATA, label: BIOME_LABELS[b]?.[lang] ?? b })),
  };
}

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
