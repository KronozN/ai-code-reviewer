"use client";
/** One review's details and its similar reviews. Mount with key={reviewId}. */
import { useEffect, useState } from "react";
import { SIMILAR_LIMIT } from "@/constants";
import { errorMessage } from "@/lib/errors/api-error";
import { fetchReviewDetail, fetchSimilarReviews } from "@/services/reviews.service";
import type { ReviewDetail, SimilarReview } from "@/types";

export function useReviewDetail(reviewId: number) {
  const [detail, setDetail] = useState<ReviewDetail | null>(null);
  const [similar, setSimilar] = useState<SimilarReview[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const ctrl = new AbortController();
    fetchReviewDetail(reviewId, ctrl.signal)
      .then(setDetail)
      .catch((err) => !ctrl.signal.aborted && setError(errorMessage(err, "Could not load this review")));
    fetchSimilarReviews(reviewId, SIMILAR_LIMIT, ctrl.signal)
      .then(setSimilar)
      .catch(() => !ctrl.signal.aborted && setSimilar([]));
    return () => ctrl.abort();
  }, [reviewId]);

  return { detail, similar, error };
}
