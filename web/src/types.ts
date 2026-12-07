// Shapes of the static JSON bundle written by pipeline/builders/emit.py.

export type Status = "ok" | "estimated" | "na" | "blocked";

export interface MetricRecord {
  value: number | boolean | null;
  status: Status;
  year: string | null;
  source: string | null;
  is_estimated: boolean;
  note: string | null;
}

export type Metrics = Record<string, MetricRecord>;

export interface CmaRegion {
  id: string;
  level: "cma";
  cmatype: "B" | "CA";
  name: string;
  dguid: string;
  pruids: string[];
  peer_set: boolean;
  metrics: Metrics;
}

export interface ErRegion {
  id: string;
  level: "er";
  name: string;
  pruids: string[];
  peer_set: boolean;
  metrics: Metrics;
}

export interface PrRegion {
  id: string;
  level: "pr";
  name: string;
  name_fr: string;
  metrics: Metrics;
}

export interface Regions {
  cma: CmaRegion[];
  er: ErRegion[];
  pr: PrRegion[];
  cd_ids: string[];
}

export interface GridColumns {
  q: number[];
  r: number[];
  biome: number[];
  pr: string[];
  er: string[];
  cd: string[];
  cma: (string | null)[];
}

export interface Grid {
  meta: {
    crs: string;
    orientation: string;
    spacing_m: number;
    hex_area_km2: number;
    count: number;
    biome_order?: string[];
    members?: string[];
    area_check?: { max_rel_dev_pct: number };
  };
  columns: GridColumns;
}

export interface StageDetail {
  score: number | null;
  indicators: Record<string, number>;
  missing: Record<string, string>;
  strong: boolean;
}

export interface ScoredRegion {
  id: string;
  name: string;
  level: "cma" | "er";
  stages: Record<"science" | "patents" | "startups" | "scaleup", StageDetail>;
  track1: {
    breaks: { from: string; to: string; drop: number }[];
    ip_leakage_warning: boolean;
    outcome: { label: string; missing_stages?: string[] };
  };
  track2: {
    base: number | null;
    base_partial: boolean;
    reach: number | null;
    category: { label: string; missing?: string[] };
  };
}

export interface Scores {
  // rules.ip_leakage_assessable is false while only CIPO data exists (audit M3); older bundles omit it.
  cma: { regions: ScoredRegion[]; rules?: { ip_leakage_assessable?: boolean } };
  er: { regions: ScoredRegion[] };
}

export interface Yield {
  metric: string;
  label: string;
  value: number | null;
  status: Status;
  is_estimated: boolean;
  year: string | null;
}

export interface City {
  id: string;
  name: string;
  cmatype: "B" | "CA";
  q: number;
  r: number;
  yields: Record<"gold" | "science" | "industry" | "growth", Yield>;
}

export interface Wonder {
  rank: number;
  openalex_id: string;
  name: string;
  city: string | null;
  citations_received_2021_2025: number;
  q: number;
  r: number;
}

export interface Beacon {
  name: string;
  postal_code: string;
  fsa: string;
  q: number;
  r: number;
  cma: string | null;
  pr: string;
  source_url: string;
}

export interface ComputeSite {
  id: string;
  name: string;
  location: string | null;
  org_type: string | null;
  geo_precision: string | null;
  source_url: string | null;
  source_date: string | null;
  q: number;
  r: number;
  cma: string | null;
  er: string;
  pr: string;
}

export interface MapFeatures {
  cities: City[];
  wonders: { source: string; rule: string; items: Wonder[] };
  beacons: { status: string; reason?: string; source?: string; method?: string; items: Beacon[] };
  ai_compute: { status: string; scope: string; source: string; license: string | null; generated: string | null; credit: string; items: ComputeSite[] };
}

export interface Layer {
  display: boolean;
  conditions: string[];
  reason?: string;
  caveats?: string[];
  scope?: string;
}

export type Layers = Record<string, Layer>;

export interface Finding {
  id: string;
  layer: string;
  metric: string;
  highlight: { level: "cma" | "pr" | "er"; ids: string[] };
  year: string;
  source: string;
  title: { en: string; fr: string };
  text: { en: string; fr: string };
  caveat: { en: string; fr: string };
}

export interface ProvenanceInput {
  path: string;
  source: string | null;
  source_url: string | null;
  table_id: string | null;
  data_year: string | number | null;
  sha256: string | null;
  fetched_at: string | null;
}

export interface Provenance {
  built_at: string;
  phase: number;
  builders: string[];
  inputs: ProvenanceInput[];
  insets: string[];
}

export interface ExcludedRecord {
  name: string;
  own_works_2021_2025: number;
  cmauid: string | null;
}

export interface ExcludedGroup {
  records: number;
  own_works_2021_2025: number;
  top: ExcludedRecord[];
}

export interface ScienceRegionContext {
  government_records: number;
  government_own_works: number;
  coverage_pct?: number;
  institutions?: number;
  institutions_queried?: number;
}

export interface ScienceContext {
  rule_government: string;
  government: ExcludedGroup;
  umbrellas: ExcludedGroup;
  unlocated: ExcludedGroup;
  top_n_cap: number;
  by_cma: Record<string, ScienceRegionContext>;
  by_er: Record<string, ScienceRegionContext>;
  note_own_works: string;
}

export interface Bundle {
  science: ScienceContext;
  grid: Grid;
  regions: Regions;
  scores: Scores;
  features: MapFeatures;
  layers: Layers;
  findings: Finding[];
  provenance: Provenance;
}

export type Lang = "en" | "fr";

export type LensId = "terrain" | "economy_gdp" | "business_density" | "venture_capital" | "science"
  | "innovation_chain" | "federal_reach" | "patents_ip" | "intl_patents" | "stem_workforce" | "research_chairs" | "tech_funding" | "ai_talent";

export type Selection =
  | { level: "cma"; id: string }
  | { level: "er"; id: string }
  | { level: "pr"; id: string }
  | null;

// preservation.json (pipeline/builders/preservation.py): PREMIS-style events and the SHA-256
// manifest of the published data files. Loaded only when the Preservation record is opened.
export interface PreservationFile {
  path: string;
  bytes: number;
  sha256: string;
  format: { mime: string; basis: string; charset?: string | null } | null;
  validation: { ok: boolean; note: string };
}

export interface PreservationEvent {
  id: string;
  type: string;
  agent: string;
  date: string | { from: string; to: string } | null;
  outcome: "success" | "failure";
  objects: number;
  detail: string;
  failed?: string[];
}

export interface Preservation {
  created: string;
  standard: { events: string; vocabulary: string; manifest: string };
  summary: {
    sources: number; sources_feeding_map: number; source_bytes: number; fixity_pass: number;
    format_valid: number; bundle_files: number; bundle_bytes: number; payload_oxum: string;
  };
  agents: { id: string; type: string; name: string }[];
  events: PreservationEvent[];
  bundle: PreservationFile[];
}
