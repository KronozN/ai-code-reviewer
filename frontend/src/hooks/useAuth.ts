"use client";
/**
 * Session state for client pages. The token store is external (localStorage), so it
 * is read with useSyncExternalStore; the server render always sees "signed out".
 *
 * SECURITY: these guards are UX only (they decide which screen to show). Every
 * protected API route checks the token server-side.
 */
import { useEffect, useSyncExternalStore } from "react";
import { useRouter } from "next/navigation";
import { ROUTES } from "@/constants";
import { clearToken, getToken, hasUsableToken, subscribeToken } from "@/lib/security/token";

const serverSnapshot = () => false;

export function useIsSignedIn(): boolean {
  return useSyncExternalStore(subscribeToken, hasUsableToken, serverSnapshot);
}

/** For protected pages: returns true once signed in; otherwise sends the user to login. */
export function useRequireAuth(): boolean {
  const router = useRouter();
  const signedIn = useIsSignedIn();
  useEffect(() => {
    if (hasUsableToken()) return;
    if (getToken()) clearToken(); // expired: forget it
    router.replace(ROUTES.login);
  }, [router, signedIn]);
  return signedIn;
}

/** For public pages (landing, login, register): signed-in users go to the dashboard. */
export function useRedirectIfSignedIn(to: string = ROUTES.dashboard): void {
  const router = useRouter();
  const signedIn = useIsSignedIn();
  useEffect(() => {
    if (signedIn) router.replace(to);
  }, [router, signedIn, to]);
}
