/** Dashboard filter state helpers: defaults, comparison, query-string building. */
import { LIMITS } from "@/constants";
import type { ReviewFilters } from "@/types";

export const EMPTY_FILTERS: Readonly<ReviewFilters> = Object.freeze({
  q: "",
  project: "",
  language: "",
  date_from: "",
  date_to: "",
  min_score: "",
  max_score: "",
});

export function hasActiveFilters(f: ReviewFilters): boolean {
  return (Object.keys(EMPTY_FILTERS) as (keyof ReviewFilters)[]).some((k) => f[k] !== "");
}

export function sameFilters(a: ReviewFilters, b: ReviewFilters): boolean {
  return (Object.keys(EMPTY_FILTERS) as (keyof ReviewFilters)[]).every((k) => a[k] === b[k]);
}

function clampScore(v: string): string {
  if (v.trim() === "") return "";
  const n = Math.round(Number(v));
  return Number.isFinite(n) ? String(Math.min(100, Math.max(0, n))) : "";
}

/** The user's IANA time zone, so "today" in a date range means their today. */
export function browserTimeZone(): string {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
  } catch {
    return "UTC";
  }
}

/**
 * Query string for the /reviews endpoints. Values are normalised (trimmed, scores
 * clamped) and URL-encoded by URLSearchParams; the server validates them again.
 */
export function filterQuery(f: ReviewFilters, extra: Record<string, string | number> = {}): string {
  const params = new URLSearchParams();
  const normalised: ReviewFilters = {
    ...f,
    q: f.q.trim().slice(0, LIMITS.searchMax),
    min_score: clampScore(f.min_score),
    max_score: clampScore(f.max_score),
  };
  for (const [k, v] of Object.entries(normalised)) if (v !== "") params.set(k, v);
  params.set("tz", browserTimeZone());
  for (const [k, v] of Object.entries(extra)) params.set(k, String(v));
  return params.toString();
}

/** "60-79" -> { min_score: "60", max_score: "79" } for clicking a score band. */
export function scoreBandFilter(band: string): Pick<ReviewFilters, "min_score" | "max_score"> {
  const [min = "", max = ""] = band.split("-");
  return { min_score: min, max_score: max };
}
