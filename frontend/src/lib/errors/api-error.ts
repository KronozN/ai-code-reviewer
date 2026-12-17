/**
 * One error type for every failed API call, with a message that is safe to show.
 *
 * The backend returns either FastAPI's `{detail: string | [{msg}]}` or the app's
 * `{error: {code, message, request_id}}`. Anything else (HTML error pages, network
 * failures) becomes a generic message: raw server output is never shown to users.
 */

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly requestId?: string
  ) {
    super(message);
    this.name = "ApiError";
  }

  get isUnauthorized(): boolean {
    return this.status === 401;
  }
}

const GENERIC: Record<number, string> = {
  0: "Can't reach the server. Check your connection and try again.",
  413: "That request is too large.",
  429: "Too many requests. Please wait a moment and try again.",
  500: "Something went wrong on our side. Please try again.",
};

function isRecord(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null;
}

/** Extract a user-facing message from a parsed error body. */
export function messageFromBody(body: unknown): string | null {
  if (!isRecord(body)) return null;
  if (isRecord(body.error) && typeof body.error.message === "string") return body.error.message;
  const detail = body.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const msgs = detail
      .map((d) => (isRecord(d) && typeof d.msg === "string" ? d.msg.replace(/^Value error, /, "") : null))
      .filter((m): m is string => Boolean(m));
    return msgs.length ? msgs.join("; ") : null;
  }
  return null;
}

export async function apiErrorFromResponse(res: Response): Promise<ApiError> {
  const body: unknown = await res.json().catch(() => null);
  const requestId = res.headers.get("X-Request-ID") ?? undefined;
  // 5xx bodies are never shown verbatim
  const message =
    (res.status < 500 ? messageFromBody(body) : null) ??
    GENERIC[res.status] ??
    (res.status >= 500 ? GENERIC[500] : `Request failed (${res.status})`);
  return new ApiError(message, res.status, requestId);
}

export function networkError(): ApiError {
  return new ApiError(GENERIC[0], 0);
}

/** Message for any caught value; never leaks non-API exception text. */
export function errorMessage(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback;
}

export function isUnauthorized(err: unknown): boolean {
  return err instanceof ApiError && err.isUnauthorized;
}
