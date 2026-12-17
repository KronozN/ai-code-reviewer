export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export const TOKEN_KEY = "acr_token";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string) {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken() {
  localStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
  }
}

async function errorFrom(res: Response): Promise<ApiError> {
  const body = await res.json().catch(() => ({}));
  // FastAPI validation errors arrive as a list of {loc, msg}
  const detail = Array.isArray(body.detail)
    ? body.detail.map((d: { msg?: string }) => d.msg).filter(Boolean).join("; ")
    : body.detail;
  return new ApiError(detail || `Request failed: ${res.status}`, res.status);
}

async function request(path: string, options: RequestInit = {}): Promise<Response> {
  const token = getToken();
  const res = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers,
    },
  });
  if (!res.ok) throw await errorFrom(res);
  return res;
}

export async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const res = await request(path, options);
  return res.json() as Promise<T>;
}

/** Like apiFetch, plus the X-Total-Count header for paginated lists. */
export async function apiFetchPage<T>(path: string): Promise<{ items: T; total: number }> {
  const res = await request(path);
  return { items: (await res.json()) as T, total: Number(res.headers.get("X-Total-Count") ?? 0) };
}

export interface ReviewFilters {
  q: string;
  project: string;
  language: string;
  date_from: string;
  date_to: string;
  min_score: string;
  max_score: string;
}

export const EMPTY_FILTERS: ReviewFilters = {
  q: "", project: "", language: "", date_from: "", date_to: "", min_score: "", max_score: "",
};

/** Query string for the filter endpoints; includes the browser time zone for date ranges. */
export function filterQuery(f: ReviewFilters, extra: Record<string, string | number> = {}): string {
  const params = new URLSearchParams();
  for (const [k, v] of Object.entries(f)) if (v !== "") params.set(k, String(v));
  params.set("tz", Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC");
  for (const [k, v] of Object.entries(extra)) params.set(k, String(v));
  return params.toString();
}

/** Bearer-authenticated file download (a plain link can't send the token). */
export async function downloadCsv(f: ReviewFilters): Promise<void> {
  const res = await request(`/api/v1/reviews/export.csv?${filterQuery(f)}`);
  const blob = await res.blob();
  const name =
    /filename="([^"]+)"/.exec(res.headers.get("Content-Disposition") ?? "")?.[1] ?? "code-reviews.csv";
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export interface User {
  id: number;
  email: string;
  username: string;
  full_name?: string | null;
  role: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface FeedbackIssue {
  description: string;
  suggestion?: string;
  category?: string;
  severity?: string;
}

export interface ReviewFeedback {
  overall_score?: number;
  issues?: (string | FeedbackIssue)[];
  suggestions?: { description: string; priority?: number }[];
  strengths?: string[];
}

export interface AiFeedback {
  feedback?: ReviewFeedback;
  recommendations?: { description: string; priority?: string }[];
  priority_score?: number;
  human_review_required?: boolean;
  summary?: string;
}

export interface ApiSuggestion {
  api_name: string;
  current_version?: string;
  recommended_version: string;
  confidence_score?: number;
  reasoning?: string;
}

export interface Review {
  id: number;
  project_name: string;
  language: string;
  review_status: string;
  ai_feedback: AiFeedback | null;
  human_review_required: boolean;
  priority_score: number;
  overall_score: number | null;
  file_path: string | null;
  source_url: string | null;
  created_at: string;
  updated_at: string;
}

export interface ReviewDetail extends Review {
  code_content: string;
  api_suggestions: {
    api_name: string;
    current_version?: string | null;
    recommended_version: string;
    reasoning?: string | null;
    documentation_url?: string | null;
  }[];
}

export interface SimilarReview {
  id: number;
  project_name: string;
  language: string;
  file_path: string | null;
  overall_score: number | null;
  created_at: string;
  similarity: number;
}

export interface ProjectStats {
  project_name: string;
  review_count: number;
  average_score: number | null;
  last_review_at: string;
}

export interface ReviewStats {
  total_reviews: number;
  average_score: number | null;
  human_review_required: number;
  project_count: number;
  by_language: Record<string, number>;
  issues_by_category: Record<string, number>;
  issues_by_severity: Record<string, number>;
  score_distribution: Record<string, number>;
  score_trend: { date: string; average_score: number; count: number }[];
  projects: ProjectStats[];
  top_recommendations: { description: string; count: number; priority: string }[];
}

export interface ReviewResult {
  review_id: number;
  status: string;
  feedback: AiFeedback;
  suggestions: ApiSuggestion[];
  created_at: string;
}
