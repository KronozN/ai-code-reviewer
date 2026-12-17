"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { getToken } from "@/lib/api";

/** Signed-in users skip the marketing page (and login/register) and land on their dashboard. */
export function RedirectIfSignedIn({ to = "/dashboard" }: { to?: string }) {
  const router = useRouter();
  useEffect(() => {
    if (getToken()) router.replace(to);
  }, [router, to]);
  return null;
}
