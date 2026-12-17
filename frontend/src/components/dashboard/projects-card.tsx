import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { formatDate, formatScore } from "@/utils/formatters";
import { scoreBadgeClass } from "@/utils/score";
import type { ProjectStats } from "@/types";

export function ProjectsCard({
  projects,
  selected,
  onSelect,
}: {
  projects: ProjectStats[];
  selected: string;
  onSelect: (project: string) => void;
}) {
  return (
    <Card className="border-line bg-surface-card/60 lg:col-span-3">
      <CardHeader>
        <CardTitle>Projects</CardTitle>
        <CardDescription className="text-fg-muted">Select a project to filter the dashboard.</CardDescription>
      </CardHeader>
      <CardContent>
        {projects.length === 0 ? (
          <p className="py-6 text-center text-body-sm text-fg-subtle">No projects match these filters.</p>
        ) : (
          <Table>
            <TableHeader>
              <TableRow className="border-line">
                <TableHead>Project</TableHead>
                <TableHead className="text-right">Reviews</TableHead>
                <TableHead className="text-right">Avg score</TableHead>
                <TableHead className="text-right">Last review</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {projects.map((p) => (
                <TableRow key={p.project_name} className={`border-line ${selected === p.project_name ? "bg-primary-subtle/40" : ""}`}>
                  <TableCell>
                    <button
                      type="button"
                      onClick={() => onSelect(selected === p.project_name ? "" : p.project_name)}
                      className="font-medium text-fg-default hover:text-primary-text hover:underline"
                    >
                      {p.project_name}
                    </button>
                  </TableCell>
                  <TableCell className="text-right tabular-nums">{p.review_count}</TableCell>
                  <TableCell className="text-right">
                    <Badge variant="secondary" className={scoreBadgeClass(p.average_score)}>
                      {formatScore(p.average_score)}
                    </Badge>
                  </TableCell>
                  <TableCell className="text-right text-body-sm text-fg-muted">{formatDate(p.last_review_at)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </CardContent>
    </Card>
  );
}
