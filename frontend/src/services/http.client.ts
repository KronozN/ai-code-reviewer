/**
 * The only module that calls fetch(). Adds the API origin and Bearer token,
 * turns failures into ApiError, and signs the user out on 401.
 */
import { API_URL } from "@/lib/config/env";
import { ApiError, apiErrorFromResponse, networkError } from "@/lib/errors/api-error";
import { clearToken, getToken } from "@/lib/security/token";

export interface RequestOptions {
  method?: "GET" | "POST";
  body?: BodyInit;
  contentType?: string;
  signal?: AbortSignal;
  /** Send the stored token (default true). */
  auth?: boolean;
}

export async function request(path: string, opts: RequestOptions = {}): Promise<Response> {
  if (!path.startsWith("/")) throw new Error("API paths must be relative to the API origin");
  const headers: Record<string, string> = { Accept: "application/json" };
  if (opts.contentType) headers["Content-Type"] = opts.contentType;
  const token = opts.auth === false ? null : getToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      method: opts.method ?? "GET",
      headers,
      body: opts.body,
      signal: opts.signal,
      credentials: "omit", // bearer auth only; never send cookies cross-origin
      cache: "no-store", // responses are per-user
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") throw err;
    throw networkError();
  }
  if (!res.ok) {
    const error = await apiErrorFromResponse(res);
    if (error.isUnauthorized && token) clearToken(); // expired/revoked session
    throw error;
  }
  return res;
}

export async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  return (await request(path, { signal })).json() as Promise<T>;
}

export async function postJson<T>(path: string, body: unknown, opts: Omit<RequestOptions, "body" | "contentType" | "method"> = {}): Promise<T> {
  const res = await request(path, { ...opts, method: "POST", body: JSON.stringify(body), contentType: "application/json" });
  return res.json() as Promise<T>;
}

export async function postForm<T>(path: string, form: Record<string, string>, opts: Omit<RequestOptions, "body" | "contentType" | "method"> = {}): Promise<T> {
  const res = await request(path, {
    ...opts,
    method: "POST",
    body: new URLSearchParams(form),
    contentType: "application/x-www-form-urlencoded",
  });
  return res.json() as Promise<T>;
}

export { ApiError };
