import type { Lang, LensId, MetricRecord, PrRegion, Status } from "./types";

type Dict = Record<string, { en: string; fr: string }>;

export const UI: Dict = {
  title: { en: "Atlas of Canadian Innovation", fr: "Atlas de l'innovation canadienne" },
  subtitle: {
    en: "Where Canada turns science into companies, on an equal-area hex map",
    fr: "Où le Canada transforme la science en entreprises, sur une carte hexagonale à aires égales",
  },
  lens: { en: "Lens", fr: "Lentille" },
  howToRead: { en: "How to read", fr: "Mode d'emploi" },
  language: { en: "Français", fr: "English" },
  languageLabel: { en: "Switch to French", fr: "Passer à l'anglais" },
  view4x: { en: "4X view", fr: "Vue 4X" },
  view4xLabel: {
    en: "Open the 4X hex view (Godot; same data, same rules)",
    fr: "Ouvrir la vue hexagonale 4X (Godot; mêmes données, mêmes règles)",
  },
  findings: { en: "Key findings", fr: "Constats clés" },
  rankings: { en: "Rankings", fr: "Classements" },
  explorer: { en: "Region Explorer", fr: "Explorateur de régions" },
  intro: { en: "Three ways into the map", fr: "Trois façons d'entrer dans la carte" },
  close: { en: "Close", fr: "Fermer" },
  loading: { en: "Loading the atlas…", fr: "Chargement de l'atlas…" },
  loadError: { en: "The atlas data could not be loaded.", fr: "Les données de l'atlas n'ont pas pu être chargées." },
  selectHint: {
    en: "Select a hex, a city, a table row or a dot to inspect a region.",
    fr: "Sélectionnez un hexagone, une ville, une ligne du tableau ou un point pour examiner une région.",
  },
  zoom: { en: "Zoom", fr: "Zoom" },
  zoomIn: { en: "Zoom in", fr: "Zoom avant" },
  zoomOut: { en: "Zoom out", fr: "Zoom arrière" },
  detail10: { en: "10 km detail", fr: "Détail à 10 km" },
  hiddenLens: { en: "Not shown yet", fr: "Pas encore affiché" },
  estimated: { en: "estimated", fr: "estimation" },
  notAvailable: { en: "Not available", fr: "Non disponible" },
  na: { en: "N/A", fr: "S.O." },
  pending: { en: "Pending verification", fr: "En attente de vérification" },
  source: { en: "Source", fr: "Source" },
  year: { en: "Year", fr: "Année" },
  cma: { en: "Census metropolitan area", fr: "Région métropolitaine de recensement" },
  ca: { en: "Census agglomeration", fr: "Agglomération de recensement" },
  er: { en: "Economic region", fr: "Région économique" },
  pr: { en: "Province or territory", fr: "Province ou territoire" },
  economy: { en: "Economy", fr: "Économie" },
  business: { en: "Business", fr: "Entreprises" },
  science: { en: "Science", fr: "Science" },
  chain: { en: "Innovation chain", fr: "Chaîne d'innovation" },
  capital: { en: "Venture capital (province)", fr: "Capital de risque (province)" },
  patentsFunding: { en: "Patents & federal funding", fr: "Brevets et financement fédéral" },
  unavailableData: { en: "Not available yet", fr: "Pas encore disponible" },
  stageScores: { en: "Stage percentiles (0–100, median 50)", fr: "Centiles par étape (0 à 100, médiane 50)" },
  outcome: { en: "Diagnosis", fr: "Diagnostic" },
  notComputable: { en: "Not computable: missing", fr: "Impossible à calculer : il manque" },
  boundaryFlag: {
    en: "GDP uses older CMA boundaries than population; compare with care.",
    fr: "Le PIB repose sur des limites de RMR plus anciennes que la population; comparer avec prudence.",
  },
  axisX: { en: "Horizontal axis", fr: "Axe horizontal" },
  axisY: { en: "Vertical axis", fr: "Axe vertical" },
  sizeByPop: { en: "Size by population", fr: "Taille selon la population" },
  logScale: { en: "log", fr: "log" },
  cmasN: { en: "census metropolitan areas", fr: "régions métropolitaines de recensement" },
  provinces: { en: "Provinces and territories", fr: "Provinces et territoires" },
  cmasTab: { en: "CMAs", fr: "RMR" },
  name: { en: "Name", fr: "Nom" },
  province: { en: "Province", fr: "Province" },
  wonders: { en: "University Wonders", fr: "Merveilles universitaires" },
  beacons: { en: "Global Innovation Cluster head office", fr: "Siège d'une grappe d'innovation mondiale" },
  govHq: {
    en: "Government research headquartered here is not credited to this city: {n} government bodies ({w} of their own works, 2021–2025) are reported as government totals.",
    fr: "La recherche gouvernementale dont le siège est ici n'est pas attribuée à cette ville : {n} organismes gouvernementaux ({w} de leurs propres publications, 2021-2025) sont présentés comme total gouvernemental.",
  },
  govHqRegion: {
    en: "Government research headquartered here is not credited to this region: {n} government bodies ({w} of their own works, 2021–2025) are reported as government totals.",
    fr: "La recherche gouvernementale dont le siège est ici n'est pas attribuée à cette région : {n} organismes gouvernementaux ({w} de leurs propres publications, 2021-2025) sont présentés comme total gouvernemental.",
  },
  scienceHqFlag: {
    en: "Hollow points host federal or provincial government research that is reported as a government total, not credited to the city.",
    fr: "Les points creux accueillent de la recherche gouvernementale fédérale ou provinciale présentée comme total gouvernemental, et non attribuée à la ville.",
  },
  coverage: {
    en: "Counts cover the {q} most active of {i} institutions here ({c}% of their output).",
    fr: "Les données couvrent les {q} établissements les plus actifs sur {i} ({c} % de leur production).",
  },
  aiCompute: { en: "AI compute & infrastructure (BC only)", fr: "Calcul et infrastructures d'IA (C.-B. seulement)" },
  aiComputeCredit: { en: "BC AI Ecosystem Compass, bc-aicompass.ca (CC BY 4.0)", fr: "BC AI Ecosystem Compass, bc-aicompass.ca (CC BY 4.0)" },
  checked: { en: "checked", fr: "vérifié le" },
  precisionCentroid: { en: "city-level location", fr: "localisation à l'échelle de la ville" },
  beaconNote: {
    en: "Head office only; cluster members and projects are across Canada.",
    fr: "Siège seulement; les membres et les projets de la grappe sont répartis partout au Canada.",
  },
  wonderRank: { en: "Wonder", fr: "Merveille" },
  citations: { en: "citations received 2021–2025", fr: "citations reçues 2021-2025" },
  legend: { en: "Legend", fr: "Légende" },
  noData: { en: "no data", fr: "aucune donnée" },
  noDeals: { en: "no deals", fr: "aucune transaction" },
  caEstimated: { en: "census agglomeration (estimated, not ranked)", fr: "agglomération de recensement (estimation, non classée)" },
  outsideCma: { en: "outside a CMA", fr: "hors RMR" },
  disclaimer: {
    en: "Personal project, not an official Government of Canada, Statistics Canada, or ISED product.",
    fr: "Projet personnel, et non un produit officiel du gouvernement du Canada, de Statistique Canada ou d'ISDE.",
  },
  skip: { en: "Skip to the map", fr: "Aller à la carte" },
};

export function t(key: keyof typeof UI | string, lang: Lang): string {
  const e = UI[key];
  return e ? e[lang] : key;
}

export const LENSES: { id: LensId; en: string; fr: string }[] = [
  { id: "terrain", en: "Terrain", fr: "Relief et couverture" },
  { id: "economy_gdp", en: "Economy: GDP per person", fr: "Économie : PIB par habitant" },
  { id: "business_density", en: "Business density", fr: "Densité d'entreprises" },
  { id: "venture_capital", en: "Venture capital", fr: "Capital de risque" },
  { id: "science", en: "Science & citations", fr: "Science et citations" },
  { id: "innovation_chain", en: "Where the chain breaks", fr: "Où la chaîne se brise" },
  { id: "federal_reach", en: "Deep tech & federal reach", fr: "Technologies de pointe et portée fédérale" },
  { id: "patents_ip", en: "Patents & IP ownership", fr: "Brevets et propriété de la PI" },
  { id: "intl_patents", en: "International patents (PCT)", fr: "Brevets internationaux (PCT)" },
  { id: "stem_workforce", en: "STEM workforce", fr: "Main-d'œuvre STIM" },
  { id: "research_chairs", en: "Research chairs", fr: "Chaires de recherche" },
  { id: "tech_funding", en: "AI, quantum & chips funding", fr: "Financement IA, quantique et puces" },
  { id: "ai_talent", en: "AI chairs", fr: "Chaires en IA" },
];

// French versions of the reasons in layers.json (which are written in English by the builder).
export const LAYER_REASON_FR: Record<string, string> = {
  science: "Les règles N1 (organismes gouvernementaux) et N2 (régions économiques) sont mises en œuvre, mais pas encore vérifiées de façon indépendante.",
  innovation_chain: "L'étape Brevets a besoin des secteurs postaux pondérés selon la population (F10).",
  federal_reach: "Les bénéficiaires sont situés par secteurs postaux pondérés selon la population (F10), pas encore construits.",
  patents_ip: "Les inventeurs sont situés par secteurs postaux pondérés selon la population (F10), pas encore construits.",
  tech_funding: "Les bénéficiaires sont situés par secteurs postaux pondérés selon la population (F10), pas encore construits.",
  intl_patents: "Il faut les archives REGPAT de l'OCDE et les divisions de recensement pondérées selon la population (F10).",
  cluster_beacons: "Aucune source primaire n'indique l'emplacement des grappes (les pages d'ISDE n'en nomment aucun).",
  ai_talent: "La liste des chaires en IA Canada-CIFAR n'a pas encore été enregistrée depuis cifar.ca et analysée.",
};

// Reasons that apply to any layer (layers.json "reason" in English -> French).
export const REASON_FR: Record<string, string> = {
  "data conditions are met; waiting for an independent audit verdict (SPEC §5.8)":
    "Les données sont prêtes; la couche attend le verdict d'une vérification indépendante (SPEC §5.8).",
};

/** A hidden layer's reason in the reader's language: shared reasons first, then the per-layer French text. */
export function layerReason(id: string, reason: string | undefined, lang: Lang): string {
  if (lang !== "fr") return reason ?? "";
  return (reason && REASON_FR[reason]) ?? LAYER_REASON_FR[id] ?? reason ?? "";
}

/** Re-audit R2: the part of a shown value's note a reader must see beside it (one dominant agreement, or a real 0). */
export function valueNote(note: string | null | undefined, lang: Lang): string | null {
  const one = /^one agreement is (\d+)% of this total/.exec(note ?? "");
  if (one) return lang === "fr" ? `une seule entente représente ${one[1]} % de ce total` : `one agreement is ${one[1]}% of this total`;
  if ((note ?? "").startsWith("0: no disclosed agreement"))
    return lang === "fr" ? "0 : aucune entente divulguée de ce type n'est située ici (ententes de plus de 25 000 $)"
      : "0: no disclosed agreement of this kind placed here (agreements over $25k)";
  return null;
}

export const METRIC_LABELS: Dict = {
  population: { en: "Population", fr: "Population" },
  gdp_musd: { en: "GDP ($ millions)", fr: "PIB (millions $)" },
  gdp_per_capita: { en: "GDP per person ($)", fr: "PIB par habitant ($)" },
  business_locations_per_1k: { en: "Employer business locations per 1,000", fr: "Établissements employeurs pour 1 000 hab." },
  ki_business_locations_per_1k: {
    en: "Knowledge-intensive business locations per 1,000",
    fr: "Établissements à forte intensité de savoir pour 1 000 hab.",
  },
  science_works_2021_2025: { en: "Distinct research works (2021–25)", fr: "Publications distinctes (2021-2025)" },
  science_works_per_100k: { en: "Research works per 100k (2021–25)", fr: "Publications pour 100 000 hab. (2021-2025)" },
  science_top10_share_pct: { en: "Share in global top 10% cited (%)", fr: "Part dans le 10 % le plus cité (%)" },
  // Audit M4: an annual mean of applications, not a count of granted patents. The period (2017-2021) is shown with
  // each value, so the label carries no years (a year in a measure name would read as a figure to the Ask checker).
  patents_per_100k: { en: "Patent applications per 100k per year (annual mean)", fr: "Demandes de brevet pour 100 000 hab. par an (moyenne annuelle)" },
  pct_patents_per_100k: { en: "PCT applications per 100k per year (annual mean)", fr: "Demandes PCT pour 100 000 hab. par an (moyenne annuelle)" },
  epo_patents_per_100k: { en: "EPO applications per 100k per year (annual mean)", fr: "Demandes à l'OEB pour 100 000 hab. par an (moyenne annuelle)" },
  ip_retention_pct: { en: "Canadian-owned share of CIPO applications (%)", fr: "Part des demandes à l'OPIC détenue par des Canadiens (%)" },
  ip_transferred_abroad_pct: { en: "Transferred abroad after filing (%)", fr: "Cédées à l'étranger après le dépôt (%)" },
  federal_reach_top_agreement_pct: { en: "Largest single agreement's share of federal reach (%)", fr: "Part de la plus grande entente dans la portée fédérale (%)" },
  federal_reach_intermediary_pct: { en: "Federal reach to national pass-through organisations (%)", fr: "Portée fédérale versée à des organismes nationaux intermédiaires (%)" },
  tech_funding_top_agreement_pct: { en: "Largest single agreement's share of AI, quantum & chips funding (%)", fr: "Part de la plus grande entente dans le financement IA, quantique et puces (%)" },
  tech_funding_intermediary_pct: { en: "AI, quantum & chips funding to national pass-through organisations (%)", fr: "Financement IA, quantique et puces versé à des organismes nationaux intermédiaires (%)" },
  vc_per_capita: { en: "Venture capital per person ($)", fr: "Capital de risque par habitant ($)" },
  vc_musd: { en: "Venture capital ($ millions)", fr: "Capital de risque (millions $)" },
  vc_deals: { en: "Venture capital deals", fr: "Transactions de capital de risque" },
  gerd_pct_gdp: { en: "R&D spending (% of GDP)", fr: "Dépenses de R-D (% du PIB)" },
  federal_reach: { en: "Federal innovation funding per person ($/yr)", fr: "Financement fédéral de l'innovation par habitant ($/an)" },
  federal_reach_agreements: { en: "Federal innovation agreements (2021–25)", fr: "Ententes fédérales d'innovation (2021-2025)" },
  tricouncil_grants_per_capita: { en: "Research council grants per person ($/yr)", fr: "Subventions des conseils de recherche par habitant ($/an)" },
  research_chairs: { en: "Research chairs (2024–25)", fr: "Chaires de recherche (2024-2025)" },
  research_chairs_per_100k: { en: "Research chairs per 100k", fr: "Chaires de recherche pour 100 000 hab." },
  ai_chairs: { en: "Canada CIFAR AI Chairs", fr: "Chaires en IA Canada-CIFAR" },
  ai_chairs_per_100k: { en: "Canada CIFAR AI Chairs per 100k", fr: "Chaires en IA Canada-CIFAR pour 100 000 hab." },
  business_opening_rate: { en: "Business openings per 100 active (12 months)", fr: "Ouvertures d'entreprises pour 100 actives (12 mois)" },
  large_employer_locations_per_10k: { en: "Locations with 100+ employees per 10k", fr: "Établissements de 100 employés et plus pour 10 000 hab." },
  stem_share_pct: { en: "Workers in STEM occupations (%)", fr: "Travailleurs en professions STIM (%)" },
  tech_funding_per_capita: { en: "AI, quantum & chips funding per person ($/yr)", fr: "Financement IA, quantique et puces par habitant ($/an)" },
  tech_funding_ai_per_capita: { en: "of which AI ($/yr per person)", fr: "dont IA ($/an par habitant)" },
  tech_funding_quantum_per_capita: { en: "of which quantum ($/yr per person)", fr: "dont quantique ($/an par habitant)" },
  tech_funding_semiconductors_per_capita: { en: "of which semiconductors ($/yr per person)", fr: "dont semi-conducteurs ($/an par habitant)" },
  bigs_beneficiaries_per_1k: { en: "Firms with federal innovation support per 1,000", fr: "Entreprises avec soutien fédéral à l'innovation pour 1 000" },
  high_growth_density: { en: "High-growth firms", fr: "Entreprises à forte croissance" },
};

export const STAGES: Dict = {
  science: { en: "Science", fr: "Science" },
  patents: { en: "Patents & IP", fr: "Brevets et PI" },
  startups: { en: "Startups", fr: "Jeunes pousses" },
  scaleup: { en: "Scale-up & capital", fr: "Expansion et capital" },
};

export const OUTCOMES: Dict = {
  "not computable": { en: "Not computable", fr: "Impossible à calculer" },
  "Chain works": { en: "Chain works", fr: "La chaîne fonctionne" },
  "Science ahead of startups": { en: "Science ahead of startups", fr: "La science devance les jeunes pousses" },
  "Patents leaking abroad": { en: "Patents leaking abroad", fr: "Brevets qui fuient à l'étranger" },
  "Startups ahead of scaleups": { en: "Startups ahead of scale-ups", fr: "Les jeunes pousses devancent l'expansion" },
  "Growth ahead of research": { en: "Growth ahead of research", fr: "La croissance devance la recherche" },
  "Low across stages / No clear break": { en: "Low across stages / no clear break", fr: "Faible à toutes les étapes / aucune rupture nette" },
};

export const BIOME_LABELS: Dict = {
  boreal_forest: { en: "Boreal forest", fr: "Forêt boréale" },
  temperate_forest: { en: "Temperate forest", fr: "Forêt tempérée" },
  prairie_cropland: { en: "Prairie & cropland", fr: "Prairie et terres cultivées" },
  tundra: { en: "Tundra", fr: "Toundra" },
  wetland: { en: "Wetland", fr: "Milieu humide" },
  alpine_barren: { en: "Alpine & barren", fr: "Alpin et terres stériles" },
  urban: { en: "Urban", fr: "Urbain" },
  water: { en: "Water", fr: "Eau" },
};

const NF: Record<Lang, Intl.NumberFormat[]> = {
  en: [0, 1, 2].map((d) => new Intl.NumberFormat("en-CA", { minimumFractionDigits: d, maximumFractionDigits: d })),
  fr: [0, 1, 2].map((d) => new Intl.NumberFormat("fr-CA", { minimumFractionDigits: d, maximumFractionDigits: d })),
};

export function num(v: number, lang: Lang, digits = 0): string {
  const f = NF[lang][Math.max(0, Math.min(2, digits))];
  return f ? f.format(v) : String(v);
}

export function decimalsFor(metric: string): number {
  if (metric === "ki_business_locations_per_1k" || metric === "business_locations_per_1k") return 1;
  if (metric === "gerd_pct_gdp" || metric === "science_top10_share_pct") return 1;
  if (metric === "vc_per_capita") return 2;
  if (["stem_share_pct", "business_opening_rate", "large_employer_locations_per_10k", "research_chairs_per_100k",
       "ai_chairs_per_100k", "patents_per_100k", "ip_retention_pct", "pct_patents_per_100k",
       "epo_patents_per_100k", "ip_transferred_abroad_pct", "federal_reach_top_agreement_pct",
       "federal_reach_intermediary_pct", "tech_funding_top_agreement_pct", "tech_funding_intermediary_pct"].includes(metric)) return 1;
  return 0;
}

// Display a metric record: never shows a blocked or n/a value as a number, prefixes ≈ on estimates.
export function formatMetric(key: string, m: MetricRecord | undefined, lang: Lang): string {
  if (!m) return t("na", lang);
  if (m.status === "blocked") return t("notAvailable", lang);
  if (m.status === "na" || m.value === null) return t("na", lang);
  if (typeof m.value === "boolean") return m.value ? "✓" : "—";
  const s = num(m.value, lang, decimalsFor(key));
  return m.status === "estimated" ? `≈ ${s}` : s;
}

// Period labels come from the data in English ("June 2026", "YTD Q3 2026", "2026-06 / pop 2025").
export function period(s: string | null | undefined, lang: Lang): string {
  if (!s) return "";
  if (lang === "en") return s;
  return s
    .replace(/YTD Q(\d) (\d{4})/, "cumul au T$1 $2")
    .replace(/\bJune\b/, "juin")
    .replace(/\bpop\b/, "pop.");
}

// French typography puts a no-break space before a colon.
export function colon(lang: Lang): string {
  return lang === "fr" ? " :" : ":";
}

export function statusLabel(s: Status, lang: Lang): string {
  return { ok: "", estimated: t("estimated", lang), na: t("na", lang), blocked: t("notAvailable", lang) }[s];
}

export function regionName(name: string, lang: Lang): string {
  // ER names from StatCan can be bilingual "English / Français".
  const parts = name.split(" / ");
  return parts.length === 2 ? (lang === "fr" ? parts[1] ?? name : parts[0] ?? name) : name;
}

export function provinceName(p: PrRegion | undefined, lang: Lang): string {
  if (!p) return "";
  return lang === "fr" ? p.name_fr : p.name;
}
