// Client side of "Ask the atlas". The response types mirror web/worker/src/types.ts (the site tsconfig
// does not include worker/). No storage, no logging: questions and answers live in component state only.
import type { Lang, LensId, Selection } from "./types";

export interface AskSource { n: number; id: string; label: "Atlas data" | "Atlas method" | "Policy document"; title: string;
  url: string; vintage: string; region: string | null; level: "cma" | "er" | "pr" | null; }
export type SourcesReason = "no_match" | "unchecked" | "allowance" | "busy" | "error" | "rate_limited";
export type AskResult = { mode: "answer"; text: string; citations: AskSource[]; sources: AskSource[] }
  | { mode: "sources"; reason: SourcesReason; sources: AskSource[] };
type Part = { kind: "text"; text: string } | { kind: "cite"; n: number };

/** Question length limit; web/worker/src/validate.ts rejects anything longer. */
export const ASK_MAX = 500;
/** Thrown by ask() when the Worker answers 404 (ASK_ENABLED is not "true"). */
export const ASK_OFF = "ask-off";

export const askEnabled = (): boolean => import.meta.env.VITE_ASK === "1";

export function answerParts(text: string): Part[] {
  const out: Part[] = [];
  let last = 0;
  for (const m of text.matchAll(/\[(\d+)\]/g)) {
    if (m.index > last) out.push({ kind: "text", text: text.slice(last, m.index) });
    out.push({ kind: "cite", n: Number(m[1]) });
    last = m.index + m[0].length;
  }
  if (last < text.length) out.push({ kind: "text", text: text.slice(last) });
  return out;
}

export function askBody(question: string, lang: Lang, selection: Selection, lens: LensId) {
  return { question: question.trim().slice(0, ASK_MAX), lang, region: selection?.id ?? null, lens };
}

const REASONS: readonly string[] = ["no_match", "unchecked", "allowance", "busy", "error", "rate_limited"];
const LABELS: readonly string[] = ["Atlas data", "Atlas method", "Policy document"];

/** The page the panel runs on; in tests (no document) a localhost base. */
const pageBase = (): string =>
  (globalThis as { document?: { baseURI?: string } }).document?.baseURI ?? globalThis.location?.href ?? "http://localhost/";

/** A source url as the panel uses it (final review C1): "" stays "" (a source without a link); a relative url such as
 *  the corpus's "data/regions.json" or "./" resolves against the page; the result must be http(s). Protocol-relative
 *  urls ("//host", "\\host") and every other scheme (javascript:, data:) give null. */
export function resolveUrl(u: string, base: string = pageBase()): string | null {
  if (u === "") return "";
  if (/^\s|^[\\/]{2}/.test(u)) return null;
  try {
    const x = new URL(u, base);
    return x.protocol === "http:" || x.protocol === "https:" ? x.href : null;
  } catch { return null; }
}

/** A valid source with its url resolved, or null. */
function toSource(s: unknown): AskSource | null {
  if (typeof s !== "object" || s === null) return null;
  const o = s as Record<string, unknown>;
  const ok = typeof o.n === "number" && typeof o.id === "string" && typeof o.label === "string" && LABELS.includes(o.label)
    && typeof o.title === "string" && typeof o.url === "string" && typeof o.vintage === "string"
    && (o.region === null || typeof o.region === "string")
    && (o.level === null || o.level === "cma" || o.level === "er" || o.level === "pr");
  const url = ok ? resolveUrl(o.url as string) : null;
  return ok && url !== null ? { ...(o as unknown as AskSource), url } : null;
}
const sourceList = (v: unknown): AskSource[] | null =>
  (Array.isArray(v) ? v.map(toSource).filter((x): x is AskSource => x !== null) : null);

/** Validate an untrusted response body; null when it is not a recognised AskResult. */
export function normalizeResult(v: unknown): AskResult | null {
  if (typeof v !== "object" || v === null) return null;
  const o = v as Record<string, unknown>;
  const sources = sourceList(o.sources);
  if (!sources) return null;
  if (o.mode === "answer") {
    const citations = sourceList(o.citations);
    return typeof o.text === "string" && citations ? { mode: "answer", text: o.text, citations, sources } : null;
  }
  if (o.mode === "sources" && typeof o.reason === "string" && REASONS.includes(o.reason)) {
    return { mode: "sources", reason: o.reason as SourcesReason, sources };
  }
  return null;
}

const fail = (reason: SourcesReason): AskResult => ({ mode: "sources", reason, sources: [] });

/** Never throws except ASK_OFF; every other failure becomes a sources/error result. */
export async function ask(body: ReturnType<typeof askBody>, fetchImpl: typeof fetch = (...a) => fetch(...a)): Promise<AskResult> {
  let r: Response;
  try {
    r = await fetchImpl("api/ask", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    return fail("error");
  }
  if (r.status === 404) throw new Error(ASK_OFF);
  let parsed: AskResult | null = null;
  try { parsed = normalizeResult(await r.json()); } catch { /* non-JSON body */ }
  return parsed ?? fail(r.status === 429 ? "rate_limited" : "error");
}

/** The source with number n, searching the lists in order; undefined when no list has it. */
export function sourceByN(lists: AskSource[][], n: number): AskSource | undefined {
  for (const l of lists) { const s = l.find((x) => x.n === n); if (s) return s; }
  return undefined;
}

export type FollowAction = { kind: "map"; selection: { level: "cma" | "er" | "pr"; id: string } } | { kind: "open"; url: string }
  | { kind: "none" };

/** What a citation click does: select its region on the map when it has one, else open its url; a source without a
 *  url (a document the site does not serve) does nothing. */
export function followAction(s: AskSource): FollowAction {
  if (s.region && s.level) return { kind: "map", selection: { level: s.level, id: s.region } };
  return s.url ? { kind: "open", url: s.url } : { kind: "none" };
}
