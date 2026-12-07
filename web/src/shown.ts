// Which metrics the Inspector shows, per region level and section, and which layer gates each.
// Shared by Inspector.tsx, the Ask corpus builder (web/worker/corpus) and the Ask Worker, so the bot
// can only see what the map shows. Words only: no figures here.
import type { Layers, LensId } from "./types";

export const CMA_SECTIONS = {
  economy: ["population", "gdp_musd", "gdp_per_capita"],
  business: ["business_locations_per_1k", "ki_business_locations_per_1k", "business_opening_rate",
    "large_employer_locations_per_10k", "stem_share_pct"],
  science: ["science_works_per_100k", "science_top10_share_pct", "tricouncil_grants_per_capita", "research_chairs",
    "research_chairs_per_100k", "ai_chairs", "ai_chairs_per_100k"],
  patentsFunding: ["patents_per_100k", "ip_retention_pct", "ip_transferred_abroad_pct", "pct_patents_per_100k",
    "epo_patents_per_100k", "federal_reach", "federal_reach_top_agreement_pct", "federal_reach_intermediary_pct",
    "tech_funding_per_capita", "tech_funding_top_agreement_pct", "tech_funding_intermediary_pct"],
  unavailableData: ["vc_per_capita"],
} as const;

export const ER_SECTIONS = {
  economy: ["population"],
  science: ["science_works_per_100k", "science_top10_share_pct", "tricouncil_grants_per_capita", "research_chairs_per_100k",
    "ai_chairs_per_100k"],
  patentsFunding: ["patents_per_100k", "ip_retention_pct", "ip_transferred_abroad_pct", "pct_patents_per_100k",
    "epo_patents_per_100k", "federal_reach", "federal_reach_top_agreement_pct", "federal_reach_intermediary_pct",
    "tech_funding_per_capita", "tech_funding_top_agreement_pct", "tech_funding_intermediary_pct"],
} as const;

export const PR_SECTIONS = {
  economy: ["population", "gdp_musd", "gerd_pct_gdp"],
  capital: ["vc_musd", "vc_deals", "vc_per_capita"],
} as const;

// Layer (layers.json key) that must be displayed for a metric to be shown to the bot. The Inspector
// gates the science block on "science"; the others mirror the lens that maps them.
export const METRIC_LAYER: Record<string, string> = {
  science_works_per_100k: "science", science_top10_share_pct: "science", tricouncil_grants_per_capita: "science",
  research_chairs: "science", research_chairs_per_100k: "science",
  ai_chairs: "ai_talent", ai_chairs_per_100k: "ai_talent",
  patents_per_100k: "patents_ip", ip_retention_pct: "patents_ip", ip_transferred_abroad_pct: "patents_ip",
  pct_patents_per_100k: "intl_patents", epo_patents_per_100k: "intl_patents",
  federal_reach: "federal_reach", tech_funding_per_capita: "tech_funding",
  federal_reach_top_agreement_pct: "federal_reach", federal_reach_intermediary_pct: "federal_reach",
  tech_funding_top_agreement_pct: "tech_funding", tech_funding_intermediary_pct: "tech_funding",
  stem_share_pct: "stem_workforce", gdp_per_capita: "economy_gdp", business_locations_per_1k: "business_density",
  vc_per_capita: "venture_capital", vc_musd: "venture_capital", vc_deals: "venture_capital",
};

// Measures each lens colours the map by (lens.ts), used to add the selected region's cards.
export const LENS_MEASURES: Record<LensId, readonly string[]> = {
  terrain: [], economy_gdp: ["gdp_per_capita"], business_density: ["business_locations_per_1k"],
  venture_capital: ["vc_per_capita", "vc_musd", "vc_deals"], science: ["science_works_per_100k"],
  innovation_chain: ["chain"], federal_reach: ["federal_reach"], patents_ip: ["patents_per_100k", "ip_retention_pct"],
  intl_patents: ["pct_patents_per_100k", "epo_patents_per_100k"],
  stem_workforce: ["stem_share_pct"], research_chairs: ["research_chairs_per_100k"], tech_funding: ["tech_funding_per_capita"],
  ai_talent: ["ai_chairs_per_100k"],
};

export function metricShown(layers: Layers, key: string): boolean {
  const layer = METRIC_LAYER[key];
  return !layer || layers[layer]?.display === true;
}

export function shownKeys(level: "cma" | "er" | "pr"): string[] {
  const s = level === "cma" ? CMA_SECTIONS : level === "er" ? ER_SECTIONS : PR_SECTIONS;
  return Object.values(s).flat();
}
