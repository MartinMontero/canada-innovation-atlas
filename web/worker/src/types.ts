export type Lang = "en" | "fr";
export type EntryStatus = "ok" | "estimated" | "na" | "blocked" | null;
export interface Entry { id: string; vid: string; kind: "card" | "method" | "policy"; lang: Lang; title: string; text: string;
  url: string; vintage: string; region: string | null; level: "cma" | "er" | "pr" | null; measure: string | null; status: EntryStatus; }
export interface AskRequest { question: string; lang: Lang; region: string | null; lens: string | null; }
export interface Source { n: number; id: string; label: "Atlas data" | "Atlas method" | "Policy document"; title: string;
  url: string; vintage: string; region: string | null; level: "cma" | "er" | "pr" | null; }
export type SourcesReason = "no_match" | "unchecked" | "allowance" | "busy" | "error" | "rate_limited";
/** Present only when the Worker runs with EVAL=true (evaluation); never shown in the UI. */
/** Evaluation only (EVAL=true, never deployed): retrieval score; for `unchecked`, the rejected draft and the checker's reasons. */
export interface AskDebug { debug?: { best: number; draft?: string; failures?: { rule: number; detail: string }[] } }
export type AskResponse = ({ mode: "answer"; text: string; citations: Source[]; sources: Source[] }
  | { mode: "sources"; reason: SourcesReason; sources: Source[] }) & AskDebug;

export interface Env {
  ASSETS: Fetcher; AI: Ai; VEC: VectorizeIndex; DB: D1Database; KV: KVNamespace; ASK_LIMITER: RateLimit;
  ASK_ENABLED: string; GEN_MODEL: string; MIN_SCORE: string; EVAL?: string;
}
