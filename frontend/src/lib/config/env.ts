/**
 * Public (browser-visible) configuration. Only NEXT_PUBLIC_* values may live here:
 * they are inlined into the client bundle, so never put a secret in one.
 */

const DEFAULT_API_URL = "http://localhost:8000";

/** Validate the API origin at load time: absolute http(s), no credentials, no trailing slash. */
export function parseApiUrl(raw: string | undefined): string {
  const value = (raw ?? "").trim() || DEFAULT_API_URL;
  let url: URL;
  try {
    url = new URL(value);
  } catch {
    throw new Error(`NEXT_PUBLIC_API_URL is not a valid URL: ${value}`);
  }
  if (url.protocol !== "http:" && url.protocol !== "https:") {
    throw new Error("NEXT_PUBLIC_API_URL must use http or https");
  }
  if (url.username || url.password) {
    throw new Error("NEXT_PUBLIC_API_URL must not contain credentials");
  }
  return url.origin + url.pathname.replace(/\/+$/, "");
}

export const API_URL = parseApiUrl(process.env.NEXT_PUBLIC_API_URL);
export const API_DOCS_URL = `${API_URL}/docs`;
