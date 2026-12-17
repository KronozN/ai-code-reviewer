"use client";

import { useRedirectIfSignedIn } from "@/hooks/useAuth";
import { ROUTES } from "@/constants";

/** Server pages can't use hooks: this renders nothing and sends signed-in users on. */
export function RedirectIfSignedIn({ to = ROUTES.dashboard }: { to?: string }) {
  useRedirectIfSignedIn(to);
  return null;
}
