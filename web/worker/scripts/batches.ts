// Splits entries into upsert batches that stay under the embedding model's per-call context.
// bge-m3 pads every input in a call to the longest one and rejects a call above 60,000 tokens: 38 entries whose
// longest was 4,852 characters counted as 38 x 1,917 = 72,846 tokens. So the cost of a batch is its size times its
// longest entry. Tokens are estimated at 2.5 characters each (measured: 4,852 chars -> 1,917 tokens), against a
// 30,000 budget, half the model's limit.
export const MAX_ITEMS = 50;
export const MAX_TOKENS = 30_000;

export function estTokens(e: { title: string; text: string }): number {
  return Math.ceil((e.title.length + e.text.length) / 2.5);
}

export function batches<T extends { title: string; text: string }>(entries: T[], maxItems = MAX_ITEMS,
  maxTokens = MAX_TOKENS): T[][] {
  const out: T[][] = [];
  let cur: T[] = [];
  let longest = 0;
  for (const e of entries) {
    const t = estTokens(e);
    const next = Math.max(longest, t);
    if (cur.length && (cur.length >= maxItems || (cur.length + 1) * next > maxTokens)) {
      out.push(cur);
      cur = [];
    }
    if (!cur.length) longest = 0;
    cur.push(e);
    longest = Math.max(longest, t);
  }
  if (cur.length) out.push(cur);
  return out;
}
