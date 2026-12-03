import { createHash } from "node:crypto";

export type EntryKind = "card" | "method" | "policy";

export interface CorpusEntry {
  id: string;
  kind: EntryKind;
  lang: "en" | "fr";
  title: string;
  text: string;
  url: string;
  vintage: string;
  region: string | null;
  level: "cma" | "er" | "pr" | null;
  measure: string | null;
  layer: string | null;
  status: "ok" | "estimated" | "na" | "blocked" | null;
  value: number | null;
  licence: string;
  hash: string;
}

export const ATLAS_LICENCE = "Atlas of Canadian Innovation; source licences listed in data/provenance.json";

export function hashEntry(e: Omit<CorpusEntry, "hash">): string {
  const { id, kind, lang, title, text, url, vintage, region, level, measure, layer, status, value, licence } = e;
  return createHash("sha256")
    .update(JSON.stringify([id, kind, lang, title, text, url, vintage, region, level, measure, layer, status, value, licence]))
    .digest("hex");
}
