// Source records for the evaluation runner: which entries came back, and how many are in the question's language.
// Languages come from the published corpus (data/processed/chat/corpus.jsonl), not from guessing at id formats.

export type EvalSource = { id: string; lang: "en" | "fr" | null; cited: boolean };
export type SourceSummary = { ids: EvalSource[]; same_lang: number; total: number };

export function langIndex(corpusJsonl: string): Map<string, "en" | "fr"> {
  const out = new Map<string, "en" | "fr">();
  for (const line of corpusJsonl.split("\n")) {
    if (!line.trim()) continue;
    const e = JSON.parse(line) as { id: string; lang: "en" | "fr" };
    out.set(e.id, e.lang);
  }
  return out;
}

// `sources` is the reply's full list; `citations` (answers only) are the ones the text cites.
// An id missing from the corpus gets lang null and does not count as the question's language.
export function summarize(sources: { id: string }[] | undefined, citations: { id: string }[] | undefined,
                          qLang: "en" | "fr", langs: Map<string, "en" | "fr">): SourceSummary {
  const cited = new Set((citations ?? []).map((c) => c.id));
  const ids = (sources ?? []).map((s) => ({ id: s.id, lang: langs.get(s.id) ?? null, cited: cited.has(s.id) }));
  return { ids, same_lang: ids.filter((s) => s.lang === qLang).length, total: ids.length };
}
