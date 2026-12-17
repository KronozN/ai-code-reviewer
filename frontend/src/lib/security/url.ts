/**
 * Link safety for user-supplied URLs (code links, API docs links).
 *
 * SECURITY: the API already accepts only http(s) URLs, but the UI checks again
 * before rendering an href so a javascript:/data: URL can never become a link
 * (defence in depth). External links must also use rel="noopener noreferrer".
 */
export function safeHref(url: string | null | undefined): string | null {
  if (!url) return null;
  try {
    const u = new URL(url);
    return u.protocol === "http:" || u.protocol === "https:" ? u.toString() : null;
  } catch {
    return null;
  }
}

export const EXTERNAL_LINK_REL = "noopener noreferrer";
