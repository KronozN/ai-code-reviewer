import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { ReviewStats } from "@/types";

export function RecommendationsCard({ items }: { items: ReviewStats["top_recommendations"] }) {
  return (
    <Card className="border-line bg-surface-card/60 lg:col-span-2">
      <CardHeader>
        <CardTitle>Top recommendations</CardTitle>
        <CardDescription className="text-fg-muted">Most frequent across the filtered reviews</CardDescription>
      </CardHeader>
      <CardContent>
        {items.length === 0 ? (
          <p className="py-6 text-center text-body-sm text-fg-subtle">No recommendations yet.</p>
        ) : (
          <ol className="space-y-2">
            {items.map((r) => (
              <li key={r.description} className="flex items-start gap-3 rounded-lg border border-line bg-surface-sunken/60 px-3 py-2">
                <span className="mt-0.5 w-8 shrink-0 text-right text-body-sm font-semibold tabular-nums text-fg-default">
                  ×{r.count}
                </span>
                <span className="text-body-sm text-fg-secondary">
                  {r.description}
                  <span className="ml-1.5 text-caption text-fg-subtle">({r.priority})</span>
                </span>
              </li>
            ))}
          </ol>
        )}
      </CardContent>
    </Card>
  );
}
