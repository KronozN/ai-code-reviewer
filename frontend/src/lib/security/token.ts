/**
 * Access-token storage (browser only).
 *
 * SECURITY: the JWT lives in localStorage, so any script running on our origin can
 * read it. The Content-Security-Policy in next.config.ts is the main defence: it
 * blocks injected and third-party scripts. Never render untrusted HTML
 * (dangerouslySetInnerHTML) anywhere in the app.
 *
 * The client only *reads* the token's `exp` claim for UX (to drop an expired
 * session early). It never trusts the token's contents: the API verifies the
 * signature on every request.
 */

const TOKEN_KEY = "acr_token";
const listeners = new Set<() => void>();

function notify(): void {
  listeners.forEach((l) => l());
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(TOKEN_KEY);
  } catch {
    return null; // storage disabled (privacy mode)
  }
}

export function setToken(token: string): void {
  window.localStorage.setItem(TOKEN_KEY, token);
  notify();
}

export function clearToken(): void {
  try {
    window.localStorage.removeItem(TOKEN_KEY);
  } finally {
    notify();
  }
}

/** Subscribe to sign-in/out in this tab and others (for useSyncExternalStore). */
export function subscribeToken(listener: () => void): () => void {
  listeners.add(listener);
  const onStorage = (e: StorageEvent) => {
    if (e.key === TOKEN_KEY || e.key === null) listener();
  };
  window.addEventListener("storage", onStorage);
  return () => {
    listeners.delete(listener);
    window.removeEventListener("storage", onStorage);
  };
}

/** Seconds-since-epoch `exp` claim, or null if the token is malformed. Not a verification. */
export function readTokenExpiry(token: string): number | null {
  const part = token.split(".")[1];
  if (!part) return null;
  try {
    const json = atob(part.replace(/-/g, "+").replace(/_/g, "/"));
    const exp: unknown = JSON.parse(json).exp;
    return typeof exp === "number" ? exp : null;
  } catch {
    return null;
  }
}

/** True when a token is present and not past its expiry (30 s clock-skew allowance). */
export function hasUsableToken(now: number = Date.now()): boolean {
  const token = getToken();
  if (!token) return false;
  const exp = readTokenExpiry(token);
  return exp == null || exp * 1000 > now - 30_000;
}
