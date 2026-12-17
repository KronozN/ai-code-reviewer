"use client";
/**
 * Local, debounced editing of the dashboard filters. Keystrokes only re-render
 * the filter bar; the dashboard (and its charts) re-render once per applied change.
 */
import { useCallback, useEffect, useState } from "react";
import { FILTER_DEBOUNCE_MS } from "@/constants";
import { EMPTY_FILTERS, hasActiveFilters, sameFilters } from "@/lib/filters/review-filters";
import type { ReviewFilters } from "@/types";

export function useFilterDraft(applied: ReviewFilters, onApply: (f: ReviewFilters) => void) {
  const [draft, setDraft] = useState<ReviewFilters>(applied);
  const [synced, setSynced] = useState<ReviewFilters>(applied);

  // Filters applied from elsewhere (clicking a project or chart bar) replace the draft
  if (synced !== applied) {
    setSynced(applied);
    if (!sameFilters(applied, draft)) setDraft(applied);
  }

  useEffect(() => {
    if (sameFilters(draft, applied)) return;
    const t = setTimeout(() => onApply(draft), FILTER_DEBOUNCE_MS);
    return () => clearTimeout(t);
  }, [draft, applied, onApply]);

  /** Typed fields (search, scores): applied after a pause. */
  const setField = useCallback(<K extends keyof ReviewFilters>(key: K, value: ReviewFilters[K]) => {
    setDraft((d) => ({ ...d, [key]: value }));
  }, []);

  /** Picked fields (selects): applied immediately. */
  const setFieldNow = useCallback(
    <K extends keyof ReviewFilters>(key: K, value: ReviewFilters[K]) => {
      const next = { ...draft, [key]: value };
      setDraft(next);
      onApply(next);
    },
    [draft, onApply]
  );

  const reset = useCallback(() => {
    setDraft(EMPTY_FILTERS);
    onApply(EMPTY_FILTERS);
  }, [onApply]);

  return { draft, setField, setFieldNow, reset, active: hasActiveFilters(draft) };
}
