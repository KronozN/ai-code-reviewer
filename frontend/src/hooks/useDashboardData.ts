"use client";
/**
 * Loads dashboard stats and one page of reviews for the applied filters.
 * Stale requests are aborted, so a slow response can never overwrite a newer one.
 */
import { useEffect, useState } from "react";
import { PAGE_SIZE } from "@/constants";
import { errorMessage } from "@/lib/errors/api-error";
import { fetchReviewPage, fetchReviewStats } from "@/services/reviews.service";
import type { Review, ReviewFilters, ReviewStats } from "@/types";

interface DashboardData {
  stats: ReviewStats | null;
  reviews: Review[];
  total: number;
  error: string;
  key: string;
}

const INITIAL: DashboardData = { stats: null, reviews: [], total: 0, error: "", key: "" };

export function useDashboardData(filters: ReviewFilters, page: number, refreshKey: number, enabled: boolean) {
  const [data, setData] = useState<DashboardData>(INITIAL);
  const requestKey = JSON.stringify([filters, page, refreshKey]);

  useEffect(() => {
    if (!enabled) return;
    const ctrl = new AbortController();
    Promise.all([
      fetchReviewStats(filters, ctrl.signal),
      fetchReviewPage(filters, page, PAGE_SIZE, ctrl.signal),
    ])
      .then(([stats, { items, total }]) =>
        setData({ stats, reviews: items, total, error: "", key: requestKey })
      )
      .catch((err) => {
        if (ctrl.signal.aborted) return;
        setData((d) => ({ ...d, error: errorMessage(err, "Could not load reviews"), key: requestKey }));
      });
    return () => ctrl.abort();
  }, [enabled, filters, page, requestKey]);

  return {
    stats: data.stats,
    reviews: data.reviews,
    total: data.total,
    error: data.error,
    loading: data.key !== requestKey,
    pages: Math.max(1, Math.ceil(data.total / PAGE_SIZE)),
  };
}
