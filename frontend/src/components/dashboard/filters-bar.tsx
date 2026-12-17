"use client";

import { Button } from "@/components/ui/button";
import { LANGUAGES, LIMITS } from "@/constants";
import { useFilterDraft } from "@/hooks/useFilterDraft";
import type { ProjectStats, ReviewFilters } from "@/types";
import { RotateCcw } from "lucide-react";

export const fieldClass =
  "h-9 rounded-md border border-line bg-surface-sunken px-2.5 text-body-sm text-fg-default outline-none focus-visible:border-line-focus focus-visible:ring-2 focus-visible:ring-ring/40";

export function FiltersBar({
  applied,
  onApply,
  projects,
  error,
}: {
  applied: ReviewFilters;
  onApply: (f: ReviewFilters) => void;
  projects: ProjectStats[];
  error?: string;
}) {
  const { draft, setField, setFieldNow, reset, active } = useFilterDraft(applied, onApply);
  const selectedMissing = draft.project !== "" && !projects.some((p) => p.project_name === draft.project);

  return (
    <section aria-label="Filters" className="rounded-xl border border-line bg-surface-card/40 p-4">
      <div className="flex flex-wrap items-end gap-3">
        <div className="flex min-w-48 flex-1 flex-col gap-1">
          <label htmlFor="f-q" className="text-caption text-fg-muted">Search</label>
          <input
            id="f-q"
            type="search"
            value={draft.q}
            onChange={(e) => setField("q", e.target.value)}
            placeholder="Project or file path"
            maxLength={LIMITS.searchMax}
            className={fieldClass}
          />
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor="f-project" className="text-caption text-fg-muted">Project</label>
          <select
            id="f-project"
            value={draft.project}
            onChange={(e) => setFieldNow("project", e.target.value)}
            className={`${fieldClass} max-w-48`}
          >
            <option value="">All projects</option>
            {/* keep the selected project listed even when other filters hide it */}
            {selectedMissing && <option value={draft.project}>{draft.project}</option>}
            {projects.map((p) => (
              <option key={p.project_name} value={p.project_name}>{p.project_name}</option>
            ))}
          </select>
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor="f-lang" className="text-caption text-fg-muted">Language</label>
          <select
            id="f-lang"
            value={draft.language}
            onChange={(e) => setFieldNow("language", e.target.value)}
            className={fieldClass}
          >
            <option value="">All</option>
            {LANGUAGES.map((l) => <option key={l} value={l}>{l}</option>)}
          </select>
        </div>
        <fieldset className="flex flex-col gap-1">
          <legend className="mb-1 text-caption text-fg-muted">Date range</legend>
          <div className="flex items-center gap-1.5">
            <input
              type="date"
              aria-label="From date"
              value={draft.date_from}
              max={draft.date_to || undefined}
              onChange={(e) => setField("date_from", e.target.value)}
              className={fieldClass}
            />
            <span className="text-fg-subtle">–</span>
            <input
              type="date"
              aria-label="To date"
              value={draft.date_to}
              min={draft.date_from || undefined}
              onChange={(e) => setField("date_to", e.target.value)}
              className={fieldClass}
            />
          </div>
        </fieldset>
        <fieldset className="flex flex-col gap-1">
          <legend className="mb-1 text-caption text-fg-muted">Score range</legend>
          <div className="flex items-center gap-1.5">
            <input
              type="number"
              aria-label="Minimum score"
              min={0}
              max={100}
              value={draft.min_score}
              onChange={(e) => setField("min_score", e.target.value)}
              placeholder="0"
              className={`${fieldClass} w-16`}
            />
            <span className="text-fg-subtle">–</span>
            <input
              type="number"
              aria-label="Maximum score"
              min={0}
              max={100}
              value={draft.max_score}
              onChange={(e) => setField("max_score", e.target.value)}
              placeholder="100"
              className={`${fieldClass} w-16`}
            />
          </div>
        </fieldset>
        <Button variant="ghost" size="sm" disabled={!active} onClick={reset} className="h-9 text-fg-secondary">
          <RotateCcw className="mr-1.5 h-3.5 w-3.5" /> Reset
        </Button>
      </div>
      {error && <p className="mt-3 text-body-sm text-danger-text">{error}</p>}
    </section>
  );
}
