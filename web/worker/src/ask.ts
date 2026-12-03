import { LENS_MEASURES } from "../../src/shown";
import { DAILY_CAP } from "./budget";
import { check } from "./check";
import { NO_ANSWER, buildMessages } from "./generate";
import { MAX_OUTPUT_TOKENS, estimateNeurons, type ModelInfo } from "./models";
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
const isBusy = (err: unknown) => /\b3040\b|capacity|overloaded|\bbusy\b|too many requests|\b429\b|\b503\b/i.test(String(err));

function ordered(vids: string[], entries: Entry[]): Entry[] {
  const by = new Map(entries.map((e) => [e.vid, e]));
  return vids.map((v) => by.get(v)).filter((e): e is Entry => !!e);
}

export async function handleAsk(body: unknown, clientKey: string, deps: Deps): Promise<{ status: number; body: AskResponse }> {
  const q: AskRequest | null = validate(body);
  if (!q) return bad();
  if (!(await deps.limit(clientKey))) return { status: 429, body: { mode: "sources", reason: "rate_limited", sources: [] } };

  let textVids: string[] = [];
  let regionCards: Entry[] = [];
  try {
    if (q.region && !(await deps.regionExists(q.region))) return bad();
    const fts = ftsQuery(q.question);
    const measures = q.lens ? LENS_MEASURES[q.lens as keyof typeof LENS_MEASURES] ?? null : null;
    regionCards = q.region ? (await deps.regionCards(q.region, q.lang, measures)).slice(0, REGION_CARDS) : [];
    textVids = fts ? await deps.textSearch(fts, TOP_K) : [];
    const est = estimateNeurons(deps.model, 4000, MAX_OUTPUT_TOKENS);
    if ((await deps.spent()) + est > DAILY_CAP) {
      return { status: 200, body: sourcesOnly("allowance", [...regionCards, ...(await deps.entriesByVid(textVids.slice(0, CONTEXT)))]) };
    }
    const vec = await deps.vectorSearch(await deps.embed(q.question), TOP_K);
    const best = vec[0]?.score ?? 0;
    const fused = rrf([vec.map((m) => m.vid), textVids]).slice(0, CONTEXT);
    const retrieved = ordered(fused, await deps.entriesByVid(fused));
    const seen = new Set<string>();
    const context = [...regionCards, ...retrieved].filter((e) => (seen.has(e.id) ? false : (seen.add(e.id), true))).slice(0, CONTEXT + REGION_CARDS);
    if (best < deps.minScore && regionCards.length === 0) return { status: 200, body: sourcesOnly("no_match", retrieved) };
    if (!context.length) return { status: 200, body: sourcesOnly("no_match", []) };

    const messages = buildMessages(q, context);
    const answer = await deps.generate(messages);
    await deps.addSpend(estimateNeurons(deps.model, messages.reduce((n, m) => n + m.content.length, 0), MAX_OUTPUT_TOKENS));
    if (answer.trim() === NO_ANSWER) return { status: 200, body: sourcesOnly("no_match", context) };
    const given = new Map(context.map((e) => [e.id, e]));
    if (check(answer, q.lang, given).length) return { status: 200, body: sourcesOnly("unchecked", context) };

    const order: string[] = [];
    for (const m of answer.matchAll(/\[([^\[\]\s]+)\]/g)) if (!order.includes(m[1]!)) order.push(m[1]!);
    const num = new Map(order.map((id, i) => [id, i + 1]));
    const text = answer.replace(/\[([^\[\]\s]+)\]/g, (_, id: string) => `[${num.get(id)}]`).trim();
    const citations = order.map((id, i) => toSource(given.get(id)!, i + 1));
    const rest = context.filter((e) => !num.has(e.id)).map((e, i) => toSource(e, order.length + i + 1));
    return { status: 200, body: { mode: "answer", text, citations, sources: [...citations, ...rest] } };
  } catch (err) {
    const reason: SourcesReason = isQuota(err) ? "allowance" : isBusy(err) ? "busy" : "error";
    const fallback = await deps.entriesByVid(textVids.slice(0, CONTEXT)).catch(() => [] as Entry[]);
    return { status: 200, body: sourcesOnly(reason, [...regionCards, ...fallback]) };
  }
}
