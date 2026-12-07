import { LENS_MEASURES } from "../../src/shown";
import { DAILY_CAP } from "./budget";
import { check } from "./check";
import { buildMessages } from "./generate";
import { MAX_OUTPUT_TOKENS, estimateEmbedNeurons, estimateGenNeurons, estimateNeurons, type ModelInfo } from "./models";
import { ftsQuery, rrf } from "./retrieve";
import type { AskRequest, AskResponse, Entry, Lang, Source, SourcesReason } from "./types";
import { validate } from "./validate";

export interface Deps {
  limit(key: string): Promise<boolean>;
  regionExists(id: string): Promise<boolean>;
  embed(text: string): Promise<number[]>;
  vectorSearch(v: number[], topK: number): Promise<{ vid: string; score: number }[]>;
  textSearch(q: string, topK: number): Promise<string[]>;
  entriesByVid(vids: string[]): Promise<Entry[]>;
  regionCards(region: string, lang: Lang, measures: readonly string[] | null): Promise<Entry[]>;
  generate(messages: { role: "system" | "user"; content: string }[]): Promise<string>;
  spent(): Promise<number>;
  addSpend(n: number): Promise<void>;
  model: ModelInfo;
  minScore: number;
}

// The NO_ANSWER sentinel anywhere in the reply, tolerating text around it (M2; live evaluation 2026-12-07: "The provided
// entries do not state why ... [NO_ANSWER]"). It can only turn a reply into sources, never show one.
const NO_ANSWER_RE = /(?<![\p{L}\p{N}_])NO_ANSWER(?![\p{L}\p{N}_])/u;
const TOP_K = 20;
const CONTEXT = 8;
const REGION_CARDS = 4;
const LABEL = { card: "Atlas data", method: "Atlas method", policy: "Policy document" } as const;

const toSource = (e: Entry, n: number): Source => ({ n, id: e.id, label: LABEL[e.kind], title: e.title, url: e.url,
  vintage: e.vintage, region: e.region, level: e.level });
const sourcesOnly = (reason: SourcesReason, entries: Entry[]): AskResponse =>
  ({ mode: "sources", reason, sources: entries.map((e, i) => toSource(e, i + 1)) });
const bad = (): { status: number; body: AskResponse } => ({ status: 400, body: { mode: "sources", reason: "error", sources: [] } });
// Workers AI: 3036 account limited, 4006 daily free allocation used, 5035/3040 capacity. Matched on the message text only.
const isQuota = (err: unknown) => /\b(3036|4006|5035)\b|neurons|daily|quota|allocation/i.test(String(err));
/** Spend is recorded best-effort: a failing KV write never changes the response and is never classified as a model error. */
const recorder = (deps: Deps) => async (n: number) => { try { await deps.addSpend(n); } catch { /* ignored */ } };
const isBusy = (err: unknown) => /\b3040\b|capacity|overloaded|\bbusy\b|too many requests|\b429\b|\b503\b/i.test(String(err));

/** Region cards shown first when no lens narrows them (final review M4): the chain summary, then population and GDP. */
const SUMMARY = ["chain", "population", "gdp_per_capita", "gdp_musd"];
const summaryFirst = (cards: Entry[]): Entry[] => {
  const rank = (e: Entry) => { const i = SUMMARY.indexOf(e.measure ?? ""); return i < 0 ? SUMMARY.length : i; };
  return [...cards].sort((a, b) => rank(a) - rank(b) || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
};
/** Stable: entries in the question's language first, each group in fused order (final review I3). */
const sameLanguageFirst = (entries: Entry[], lang: Lang): Entry[] =>
  [...entries.filter((e) => e.lang === lang), ...entries.filter((e) => e.lang !== lang)];

function ordered(vids: string[], entries: Entry[]): Entry[] {
  const by = new Map(entries.map((e) => [e.vid, e]));
  return vids.map((v) => by.get(v)).filter((e): e is Entry => !!e);
}

/** `debug` (evaluation only) attaches the best vector similarity, a score and not a statistic, once it has been computed. */
export async function handleAsk(body: unknown, clientKey: string, deps: Deps, debug = false): Promise<{ status: number; body: AskResponse }> {
  const q: AskRequest | null = validate(body);
  if (!q) return bad();
  let allowed: boolean;
  try { allowed = await deps.limit(clientKey); } catch { return { status: 200, body: { mode: "sources", reason: "error", sources: [] } }; }
  if (!allowed) return { status: 429, body: { mode: "sources", reason: "rate_limited", sources: [] } };

  // Spend is summed over the request's model calls and written once, after the request settles (final review I1: one KV
  // write per request). A call's estimate counts once it was attempted, unless the error is an allowance rejection.
  let cost = 0;
  const attempt = async <T>(call: () => Promise<T>, estimate: number): Promise<T> => {
    try { const out = await call(); cost += estimate; return out; }
    catch (err) { if (!isQuota(err)) cost += estimate; throw err; }
  };
  try { return await respond(q, deps, debug, attempt); }
  finally { if (cost > 0) await recorder(deps)(cost); }
}

type Attempt = <T>(call: () => Promise<T>, estimate: number) => Promise<T>;

async function respond(q: AskRequest, deps: Deps, debug: boolean, attempt: Attempt): Promise<{ status: number; body: AskResponse }> {
  let textVids: string[] = [];
  let regionCards: Entry[] = [];
  try {
    if (q.region && !(await deps.regionExists(q.region))) return bad();
    const fts = ftsQuery(q.question);
    const measures = q.lens ? LENS_MEASURES[q.lens as keyof typeof LENS_MEASURES] ?? null : null;
    const mine = q.region ? await deps.regionCards(q.region, q.lang, measures) : [];
    regionCards = (measures ? mine : summaryFirst(mine)).slice(0, REGION_CARDS);
    textVids = fts ? await deps.textSearch(fts, TOP_K) : [];
    const est = estimateNeurons(deps.model, 4000, MAX_OUTPUT_TOKENS);
    if ((await deps.spent()) + est > DAILY_CAP) {
      return { status: 200, body: sourcesOnly("allowance", [...regionCards, ...(await deps.entriesByVid(textVids.slice(0, CONTEXT)))]) };
    }
    const vec = await deps.vectorSearch(await attempt(() => deps.embed(q.question), estimateEmbedNeurons(q.question.length)), TOP_K);
    const best = vec[0]?.score ?? 0;
    const done = (b: AskResponse, extra: { draft?: string; failures?: { rule: number; detail: string }[] } = {}):
      { status: number; body: AskResponse } => ({ status: 200, body: debug ? { ...b, debug: { best, ...extra } } : b });
    // Same-language entries go first after fusion and before the context cut (final review I3).
    const fused = rrf([vec.map((m) => m.vid), textVids]).slice(0, TOP_K);
    const retrieved = sameLanguageFirst(ordered(fused, await deps.entriesByVid(fused)), q.lang).slice(0, CONTEXT);
    const seen = new Set<string>();
    const context = [...regionCards, ...retrieved].filter((e) => (seen.has(e.id) ? false : (seen.add(e.id), true))).slice(0, CONTEXT + REGION_CARDS);
    if (best < deps.minScore && regionCards.length === 0) return done(sourcesOnly("no_match", retrieved));
    if (!context.length) return done(sourcesOnly("no_match", []));

    const messages = buildMessages(q, context);
    const promptChars = messages.reduce((n, m) => n + m.content.length, 0);
    if ((await deps.spent()) + estimateNeurons(deps.model, promptChars, MAX_OUTPUT_TOKENS) > DAILY_CAP) {
      return done(sourcesOnly("allowance", context));
    }
    const answer = await attempt(() => deps.generate(messages), estimateGenNeurons(deps.model, promptChars, MAX_OUTPUT_TOKENS));
    if (NO_ANSWER_RE.test(answer)) return done(sourcesOnly("no_match", context));
    const given = new Map(context.map((e) => [e.id, e]));
    const failures = check(answer, q.lang, given);
    if (failures.length) return done(sourcesOnly("unchecked", context), { draft: answer, failures });

    const order: string[] = [];
    for (const m of answer.matchAll(/\[([^\[\]\s]+)\]/g)) if (!order.includes(m[1]!)) order.push(m[1]!);
    const num = new Map(order.map((id, i) => [id, i + 1]));
    const text = answer.replace(/\[([^\[\]\s]+)\]/g, (_, id: string) => `[${num.get(id)}]`).trim();
    const citations = order.map((id, i) => toSource(given.get(id)!, i + 1));
    const rest = context.filter((e) => !num.has(e.id)).map((e, i) => toSource(e, order.length + i + 1));
    return done({ mode: "answer", text, citations, sources: [...citations, ...rest] });
  } catch (err) {
    const reason: SourcesReason = isQuota(err) ? "allowance" : isBusy(err) ? "busy" : "error";
    const fallback = await deps.entriesByVid(textVids.slice(0, CONTEXT)).catch(() => [] as Entry[]);
    return { status: 200, body: sourcesOnly(reason, [...regionCards, ...fallback]) };
  }
}
