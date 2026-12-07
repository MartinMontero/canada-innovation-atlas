const count = (s: string) => (s.trim() ? s.trim().split(/\s+/).length : 0);

function splitLong(p: string, max: number): string[] {
  // Split only where a sentence end is followed by whitespace, keeping every character: "1.9%" stays whole (re-audit R4).
  const sentences = p.split(/(?<=[.!?])\s+/).filter(Boolean).map((s) => `${s} `);
  const out: string[] = [];
  let cur = "";
  for (const s of sentences) {
    if (count(cur) + count(s) > max && cur) { out.push(cur.trim()); cur = ""; }
    if (count(s) > max) {                       // a single run-on sentence: hard split on words
      const w = s.trim().split(/\s+/);
      for (let i = 0; i < w.length; i += max) out.push(w.slice(i, i + max).join(" "));
      continue;
    }
    cur += s;
  }
  if (cur.trim()) out.push(cur.trim());
  return out;
}

/** Greedy packing of paragraphs into passages of at most `max` words (aiming for at least `min`). */
export function chunkWords(paragraphs: string[], min = 200, max = 400): string[] {
  const parts = paragraphs.flatMap((p) => (count(p) > max ? splitLong(p, max) : [p.trim()])).filter(Boolean);
  const out: string[] = [];
  let cur: string[] = [];
  let n = 0;
  for (const p of parts) {
    const c = count(p);
    if (n + c > max && n > 0) { out.push(cur.join(" ")); cur = []; n = 0; }
    cur.push(p); n += c;
    if (n >= min && n >= max - 20) { out.push(cur.join(" ")); cur = []; n = 0; }
  }
  if (cur.length) out.push(cur.join(" "));
  fixTail(out, min, max);
  return out;
}

/** A short last passage is merged into the one before it, or the last two are rebalanced. */
function fixTail(out: string[], min: number, max: number): void {
  if (out.length < 2 || count(out[out.length - 1] ?? "") >= min) return;
  const last = out.pop() as string;
  const prev = out.pop() as string;
  if (count(prev) + count(last) <= max) { out.push(`${prev} ${last}`); return; }
  const words = `${prev} ${last}`.split(/\s+/);
  const mid = Math.floor(words.length / 2);
  // Prefer a sentence end near the middle that keeps both halves within [min, max].
  let cut = mid;
  for (let d = 0; d < mid; d++) {
    const hit = [mid - d, mid + d].find((i) => i >= min && words.length - i >= min && i <= max && words.length - i <= max && /[.!?]$/.test(words[i - 1] ?? ""));
    if (hit) { cut = hit; break; }
  }
  out.push(words.slice(0, cut).join(" "), words.slice(cut).join(" "));
}

export function slug(s: string): string {
  return s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
}
