import { Card, CardContent } from "@/components/ui/card";
import { formatScore } from "@/utils/formatters";
import type { ReviewStats } from "@/types";

function StatTile({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <Card className="border-line bg-surface-card/60">
      <CardContent className="space-y-1 py-1">
        <p className="text-body-sm text-fg-muted">{label}</p>
        <p className="text-h3 font-semibold tabular-nums text-fg-strong">{value}</p>
        {hint && <p className="text-caption text-fg-subtle">{hint}</p>}
      </CardContent>
    </Card>
  );
}

export function SummaryTiles({ stats, filtered }: { stats: ReviewStats | null; filtered: boolean }) {
  return (
    <section aria-label="Summary" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      <StatTile label="Reviews" value={formatScore(stats?.total_reviews)} hint={filtered ? "matching filters" : "all time"} />
      <StatTile label="Average code quality" value={formatScore(stats?.average_score, "/100")} />
      <StatTile label="Projects" value={formatScore(stats?.project_count)} />
      <StatTile label="Need human review" value={formatScore(stats?.human_review_required)} />
    </section>
  );
}
