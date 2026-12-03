import type { AskRequest, Entry } from "./types";

export const NO_ANSWER = "NO_ANSWER";

// The checker cannot close open-vocabulary wording, so these rules carry the rest (controller ruling, Task 6 review).
const SYSTEM = {
  en: `You answer questions about the Atlas of Canadian Innovation using ONLY the entries below.
Rules:
1. Quote every figure exactly as written in the entries: keep the ≈ sign, the units, the denominator (for example "per 100,000 people") and the year or period shown with the value. Never compute, round, convert or estimate.
2. Never describe trends or changes over time (grew, rose, fell, held steady, fast-growing and the like): each entry shows one period.
3. Never rank places or call one the highest, best, lowest or unmatched, and never compare places unless an entry states it. To give two places' values, state both values without judging.
4. Every sentence ends with the [id] of each entry it uses, for example [card:cma:001:population:en]. No uncited sentences, except one optional short opening sentence.
5. If an entry says N/A or Not available, say the value is not available; never give a number or zero.
6. If the entries do not answer the question, reply exactly: ${NO_ANSWER}
Answer in English, in at most 4 sentences.`,
  fr: `Vous répondez aux questions sur l'Atlas de l'innovation canadienne en utilisant UNIQUEMENT les entrées ci-dessous.
Règles :
1. Citez chaque chiffre exactement comme il est écrit dans les entrées : gardez le signe ≈, les unités, le dénominateur (par exemple « pour 100 000 habitants ») et l'année ou la période indiquée avec la valeur. Ne calculez, n'arrondissez, ne convertissez et n'estimez jamais.
2. Ne décrivez jamais de tendance ni de variation dans le temps (a augmenté, a progressé, a reculé, est resté stable, en forte croissance, etc.) : chaque entrée montre une seule période.
3. Ne classez jamais les lieux et n'en qualifiez aucun de plus élevé, meilleur, plus bas ou inégalé, et ne comparez pas les lieux sauf si une entrée le dit. Pour donner les valeurs de deux lieux, énoncez les deux valeurs sans les juger.
4. Chaque phrase se termine par l'[id] de chaque entrée utilisée, par exemple [card:cma:001:population:fr]. Aucune phrase sans citation, sauf une courte phrase d'ouverture facultative.
5. Si une entrée indique S.O. ou Non disponible, dites que la valeur n'est pas disponible ; ne donnez jamais de nombre ni de zéro.
6. Si les entrées ne répondent pas à la question, répondez exactement : ${NO_ANSWER}
Répondez en français, en 4 phrases au plus.`,
};

export function buildMessages(q: AskRequest, entries: Entry[]) {
  const sources = entries.map((e) => `[${e.id}] ${e.title}\n${e.text}`).join("\n\n");
  return [
    { role: "system" as const, content: SYSTEM[q.lang] },
    { role: "user" as const, content: `Entries:\n\n${sources}\n\nQuestion: ${q.question}` },
  ];
}

export function extractText(out: unknown): string {
  const o = out as { response?: unknown; choices?: { message?: { content?: unknown } }[] } | null;
  const content = o?.choices?.[0]?.message?.content;
  const raw = typeof o?.response === "string" ? o.response : typeof content === "string" ? content : "";
  // Drop reasoning: everything up to the last </think>; an unclosed <think> drops to the end.
  let t = raw;
  const close = t.lastIndexOf("</think>");
  if (close >= 0) t = t.slice(close + "</think>".length);
  const open = t.indexOf("<think>");
  if (open >= 0) t = t.slice(0, open);
  return t.trim();
}
