const count = (s: string) => (s.trim() ? s.trim().split(/\s+/).length : 0);

function splitLong(p: string, max: number): string[] {
  const sentences = p.match(/[^.!?]+[.!?]+(\s|$)|[^.!?]+$/g) ?? [p];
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
  return out;
}

export function slug(s: string): string {
  return s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
}
