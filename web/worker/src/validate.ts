import { LENS_MEASURES } from "../../src/shown";
import type { AskRequest } from "./types";

export function validate(body: unknown): AskRequest | null {
  if (typeof body !== "object" || body === null) return null;
  const b = body as Record<string, unknown>;
  const q = typeof b.question === "string" ? b.question.trim() : "";
  if (!q || q.length > 500) return null;
  if (b.lang !== "en" && b.lang !== "fr") return null;
  const region = b.region ?? null;
  if (region !== null && (typeof region !== "string" || !/^\d{2,4}$/.test(region))) return null;
  const lens = b.lens ?? null;
  if (lens !== null && (typeof lens !== "string" || !Object.hasOwn(LENS_MEASURES, lens))) return null;
  return { question: q, lang: b.lang, region, lens };
}
