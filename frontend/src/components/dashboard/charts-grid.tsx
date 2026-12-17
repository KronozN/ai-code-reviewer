"use client";

import { memo, useMemo } from "react";
import { BarList, ChartCard, LineChart } from "@/components/dashboard/charts";
import { scoreBandFilter } from "@/lib/filters/review-filters";
import { categoryLabel, hasAnyIssues, issuesByCategoryRows } from "@/utils/feedback";
import { plural } from "@/utils/formatters";
import type { ReviewFilters, ReviewStats } from "@/types";

/** Memoised: re-renders only when the stats object changes (not on review selection or paging). */
export const ChartsGrid = memo(function ChartsGrid({
  stats,
  onFilter,
}: {
  stats: ReviewStats | null;
  onFilter: (patch: Partial<ReviewFilters>) => void;
}) {
  const empty = (stats?.total_reviews ?? 0) === 0;
  const trend = useMemo(
    () =>
      (stats?.score_trend ?? []).map((d) => ({
        label: d.date,
        value: d.average_score,
        detail: plural(d.count, "review"),
      })),
    [stats]
  );
  const categories = useMemo(() => issuesByCategoryRows(stats), [stats]);
  const bands = useMemo(
    () =>
      Object.entries(stats?.score_distribution ?? {}).map(([band, n]) => ({
        label: band,
        value: n,
        onClick: () => onFilter(scoreBandFilter(band)),
      })),
    [stats, onFilter]
  );
  const languages = useMemo(
    () =>
      Object.entries(stats?.by_language ?? {}).map(([l, n]) => ({
        label: l,
        value: n,
        onClick: () => onFilter({ language: l }),
      })),
    [stats, onFilter]
  );

  return (
    <section aria-label="Charts" className="grid gap-4 lg:grid-cols-2">
      <ChartCard
        title="Code quality over time"
        description="Average review score per day"
        empty={trend.length === 0}
        chart={<LineChart valueLabel="Average score" points={trend} />}
        table={{
          columns: ["Date", "Average score", "Reviews"],
          rows: (stats?.score_trend ?? []).map((d) => [d.date, d.average_score, d.count]),
        }}
      />
      <ChartCard
        title="Issues by category"
        description="Problems found across the filtered reviews"
        empty={!hasAnyIssues(stats)}
        chart={<BarList unit="issues" data={categories} />}
        table={{
          columns: ["Category", "Issues"],
          rows: Object.entries(stats?.issues_by_category ?? {}).map(([k, v]) => [categoryLabel(k), v]),
        }}
      />
      <ChartCard
        title="Score distribution"
        description="How many reviews fall in each score band"
        empty={empty}
        chart={<BarList unit="reviews" data={bands} />}
        table={{ columns: ["Score band", "Reviews"], rows: Object.entries(stats?.score_distribution ?? {}) }}
      />
      <ChartCard
        title="Reviews by language"
        empty={empty}
        chart={<BarList unit="reviews" data={languages} />}
        table={{ columns: ["Language", "Reviews"], rows: Object.entries(stats?.by_language ?? {}) }}
      />
    </section>
  );
});
