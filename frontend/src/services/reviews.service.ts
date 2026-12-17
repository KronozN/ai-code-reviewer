/** Review API calls. The server scopes every one of these to the signed-in user. */
import { filterQuery } from "@/lib/filters/review-filters";
import type { ReviewRequestBody } from "@/lib/validation/review";
import type {
  Review,
  ReviewDetail,
  ReviewFilters,
  ReviewPage,
  ReviewResult,
  ReviewStats,
  SimilarReview,
} from "@/types";
import { getJson, postJson, request } from "./http.client";

export function fetchReviewStats(filters: ReviewFilters, signal?: AbortSignal): Promise<ReviewStats> {
  return getJson<ReviewStats>(`/api/v1/reviews/stats?${filterQuery(filters)}`, signal);
}

export async function fetchReviewPage(
  filters: ReviewFilters,
  page: number,
  pageSize: number,
  signal?: AbortSignal
): Promise<ReviewPage> {
  const res = await request(
    `/api/v1/reviews?${filterQuery(filters, { limit: pageSize, offset: page * pageSize })}`,
    { signal }
  );
  const items = (await res.json()) as Review[];
  const total = Number(res.headers.get("X-Total-Count"));
  return { items, total: Number.isFinite(total) ? total : items.length };
}

function reviewPath(id: number): string {
  if (!Number.isSafeInteger(id) || id <= 0) throw new Error("Invalid review id");
  return `/api/v1/reviews/${id}`;
}

export function fetchReviewDetail(id: number, signal?: AbortSignal): Promise<ReviewDetail> {
  return getJson<ReviewDetail>(reviewPath(id), signal);
}

export function fetchSimilarReviews(id: number, limit: number, signal?: AbortSignal): Promise<SimilarReview[]> {
  return getJson<SimilarReview[]>(`${reviewPath(id)}/similar?limit=${limit}`, signal);
}

export function submitReview(body: ReviewRequestBody): Promise<ReviewResult> {
  return postJson<ReviewResult>("/api/v1/review", body);
}

/** Download the filtered reviews as CSV (needs the Bearer token, so a plain <a href> can't do it). */
export async function exportReviewsCsv(filters: ReviewFilters): Promise<{ blob: Blob; filename: string }> {
  const res = await request(`/api/v1/reviews/export.csv?${filterQuery(filters)}`);
  const header = res.headers.get("Content-Disposition") ?? "";
  // Only accept a plain file name from the server (no paths)
  const name = /filename="([A-Za-z0-9._-]+\.csv)"/.exec(header)?.[1] ?? "code-reviews.csv";
  return { blob: await res.blob(), filename: name };
}
