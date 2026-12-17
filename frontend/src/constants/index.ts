/** App-wide constants. Values mirror the backend's limits where noted. */

/** Languages the backend accepts (app/core/config.py SUPPORTED_LANGUAGES, minus aliases). */
export const LANGUAGES = [
  "python", "javascript", "typescript", "nodejs", "docker", "yaml", "json",
  "java", "go", "rust", "php", "ruby", "vue",
] as const;

export const CATEGORY_LABEL: Readonly<Record<string, string>> = {
  security: "Security",
  performance: "Performance",
  code_quality: "Code quality",
  api_integration: "API integration",
  documentation: "Documentation",
};

export const PAGE_SIZE = 10;
export const FILTER_DEBOUNCE_MS = 300;
export const SIMILAR_LIMIT = 5;

/** Mirrors backend validation (app/models/user.py, app/models/code_review.py). */
export const LIMITS = {
  usernameMin: 3,
  usernameMax: 50,
  passwordMin: 8,
  passwordMax: 128,
  projectNameMax: 255,
  filePathMax: 500,
  sourceUrlMax: 500,
  codeMaxChars: 100_000,
  searchMax: 100,
} as const;

export const ROUTES = {
  home: "/",
  login: "/login",
  register: "/register",
  dashboard: "/dashboard",
} as const;
