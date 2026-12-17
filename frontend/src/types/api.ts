/** Shapes of the FastAPI backend's requests and responses. */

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

/** Dashboard filters as typed into the inputs (strings; "" = not set). */
export interface ReviewFilters {
  q: string;
  project: string;
  language: string;
  date_from: string;
  date_to: string;
  min_score: string;
  max_score: string;
}

export interface ReviewPage {
  items: Review[];
  total: number;
}

export interface NewReviewInput {
  project_name: string;
  language: string;
  file_path: string;
  source_url: string;
  code_content: string;
}

export interface RegisterInput {
  email: string;
  username: string;
  full_name: string;
  password: string;
}
