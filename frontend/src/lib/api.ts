const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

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

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getToken();
  const res = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers,
    },
  });

  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `Request failed: ${res.status}`);
  }
  return res.json() as Promise<T>;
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
  created_at: string;
  updated_at: string;
}

export interface ReviewResult {
  review_id: number;
  status: string;
  feedback: AiFeedback;
  suggestions: ApiSuggestion[];
  created_at: string;
}
