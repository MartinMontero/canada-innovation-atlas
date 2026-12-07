// The parts of a retrieved entry the checker reads: place-name heading, body, and (cards) the value segment. No I/O.
import { titlePlace } from "./names";
import type { Entry } from "./types";

const ABBREV = /(?:^|[\s-])(?:St|Ste|Mt|Dr|No|Inc|Ltd|Co|Mme)$/;
/** Splits an entry into its place-name heading (cards only: up to the first sentence end that is not an abbreviation)
 *  and the rest. The title field is removed from both. */
export function splitEntry(e: Entry): { heading: string; body: string } {
  const t = e.title ? e.text.split(e.title).join(" ") : e.text;
  if (e.kind === "card") {
    const re = /\.\s/g;
    for (let m = re.exec(t); m; m = re.exec(t))
      if (!ABBREV.test(t.slice(0, m.index))) return { heading: t.slice(0, m.index), body: t.slice(m.index + 1) };
  }
  return { heading: "", body: t };
}
export const bodyText = (e: Entry): string => splitEntry(e).body;

// Where a card's source and note text starts: "Source:", "Source :", "Note:", "Note (en anglais) :", "Remarque :".
const TAIL = /(?:^|[.;]\s+)(?:Source|Note|Remarque)(?:\s*\(en anglais\))?\s*:/u;
/** The text whose numbers are quotable values (R4-6). For cards: everything before the source/note text; the numbers
 *  there are literal tokens only (table ids, periods). Other entries: the whole text. */
export function valueSegment(e: Entry): string {
  if (e.kind !== "card") return e.text;
  const m = TAIL.exec(e.text);
  return m ? e.text.slice(0, m.index) : e.text;
}

/** Place names are not claims (R3-S3): blank each cited entry's place name (and title's place part) out of an answer
 *  sentence, same length, before rank / comparative / ordinal tests. */
export function stripPlaces(s: string, entries: Entry[]): string {
  let out = s;
  for (const e of entries) {
    const names = [splitEntry(e).heading.split(" (")[0], e.title.split(" — ")[0]?.split(" (")[0]];
    for (const n of names)
      if (n && n.trim().length > 2) out = out.replace(new RegExp(esc(n.trim()), "giu"), (m) => " ".repeat(m.length));
  }
  return out;
}
export const esc = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** A card's place and province: from its title when the title has the "<place> — <label>" form, else from the text
 *  up to the first sentence end that is not an abbreviation. */
export function cardPlace(e: Entry): { place: string; parent: string } {
  if (e.title.includes(" — ")) return titlePlace(e.title);
  const re = /\.\s/g;
  for (let m = re.exec(e.text); m; m = re.exec(e.text))
    if (!ABBREV.test(e.text.slice(0, m.index))) return titlePlace(e.text.slice(0, m.index));
  return { place: "", parent: "" };
}
