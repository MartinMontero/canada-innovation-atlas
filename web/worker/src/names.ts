// Name parsing shared by the checker and the corpus builder (final review C2). No imports, no I/O.

/** The place, and its province from the parenthesis, of a heading or card title "<Place> (<type>, <province>) — <label>";
 *  the province is "" for provinces themselves (final review C2). */
export function titlePlace(title: string): { place: string; parent: string } {
  const head = title.split(" — ")[0] ?? "";
  const open = head.indexOf(" (");
  if (open < 0) return { place: head.trim(), parent: "" };
  const inner = head.slice(open + 2).replace(/\)\s*$/, "");
  const comma = inner.lastIndexOf(", ");
  return { place: head.slice(0, open).trim(), parent: comma < 0 ? "" : inner.slice(comma + 2).trim() };
}

/** The measure's name without its denominator, unit or period: "Patents per 100k" -> "Patents", "PIB par habitant ($)"
 *  -> "PIB" (final review C2). */
export const measureCore = (label: string): string => (label.split(/\s+(?:per|pour|par)\s+|\s*\(/u)[0] ?? "").trim();
