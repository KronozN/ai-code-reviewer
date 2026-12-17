"use client";
/** Dashboard actions: submit a new review, export CSV. */
import { useCallback, useState } from "react";
import { LANGUAGES } from "@/constants";
import { errorMessage } from "@/lib/errors/api-error";
import { validateNewReview } from "@/lib/validation/review";
import { exportReviewsCsv, submitReview } from "@/services/reviews.service";
import { saveBlob } from "@/utils/download";
import type { NewReviewInput, ReviewFilters } from "@/types";

const EMPTY_REVIEW: NewReviewInput = {
  project_name: "",
  language: LANGUAGES[0],
  file_path: "",
  source_url: "",
  code_content: "",
};

export function useNewReviewForm(onSubmitted: (reviewId: number) => void) {
  const [form, setForm] = useState<NewReviewInput>(EMPTY_REVIEW);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const setField = useCallback(<K extends keyof NewReviewInput>(key: K, value: NewReviewInput[K]) => {
    setForm((f) => ({ ...f, [key]: value }));
  }, []);

  const submit = useCallback(
    async (e: React.FormEvent) => {
      e.preventDefault();
      setError("");
      const checked = validateNewReview(form);
      if (!checked.ok) return setError(checked.error);
      setSubmitting(true);
      try {
        const result = await submitReview(checked.value);
        // keep project + language for the next file of the same project
        setForm((f) => ({ ...f, file_path: "", source_url: "", code_content: "" }));
        onSubmitted(result.review_id);
      } catch (err) {
        setError(errorMessage(err, "Review failed"));
      } finally {
        setSubmitting(false);
      }
    },
    [form, onSubmitted]
  );

  return { form, setField, submitting, error, submit };
}

export function useCsvExport(filters: ReviewFilters) {
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState("");

  const exportCsv = useCallback(async () => {
    setExporting(true);
    setError("");
    try {
      const { blob, filename } = await exportReviewsCsv(filters);
      saveBlob(blob, filename);
    } catch (err) {
      setError(errorMessage(err, "Export failed"));
    } finally {
      setExporting(false);
    }
  }, [filters]);

  return { exporting, error, exportCsv };
}
