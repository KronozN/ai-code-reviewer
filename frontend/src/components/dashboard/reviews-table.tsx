import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { EXTERNAL_LINK_REL, safeHref } from "@/lib/security/url";
import { formatDateTime, formatScore, plural } from "@/utils/formatters";
import { scoreBadgeClass } from "@/utils/score";
import type { Review } from "@/types";
import { ChevronLeft, ChevronRight, ExternalLink, Loader2 } from "lucide-react";

export function ReviewsTable({
  reviews,
  total,
  page,
  pages,
  loading,
  filtered,
  selected,
  onOpen,
  onPage,
}: {
  reviews: Review[];
  total: number;
  page: number;
  pages: number;
  loading: boolean;
  filtered: boolean;
  selected: number | null;
  onOpen: (id: number) => void;
  onPage: (page: number) => void;
}) {
  return (
    <Card className="border-line bg-surface-card/60">
      <CardHeader className="flex flex-row items-center justify-between">
        <div>
          <CardTitle>Reviews</CardTitle>
          <CardDescription className="text-fg-muted">
            {plural(total, "review")}
            {filtered ? " match your filters" : ""}. Select one to see its details, code and similar code.
          </CardDescription>
        </div>
        {loading && <Loader2 className="h-4 w-4 animate-spin text-fg-muted" aria-label="Loading" />}
      </CardHeader>
      <CardContent>
        {reviews.length === 0 ? (
          <p className="py-6 text-center text-body-sm text-fg-subtle">
            {filtered ? "No reviews match these filters." : "No reviews yet. Click “New review” to start."}
          </p>
        ) : (
          <>
            <Table>
              <TableHeader>
                <TableRow className="border-line">
                  <TableHead>Project</TableHead>
                  <TableHead>File</TableHead>
                  <TableHead>Language</TableHead>
                  <TableHead className="text-right">Score</TableHead>
                  <TableHead>Date</TableHead>
                  <TableHead className="w-8"><span className="sr-only">Link</span></TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {reviews.map((r) => {
                  const source = safeHref(r.source_url);
                  return (
                    <TableRow
                      key={r.id}
                      className={`cursor-pointer border-line hover:bg-surface-raised/40 ${selected === r.id ? "bg-primary-subtle/40" : ""}`}
                      onClick={() => onOpen(r.id)}
                    >
                      <TableCell className="font-medium">
                        <button
                          type="button"
                          className="text-left hover:underline"
                          onClick={(e) => {
                            e.stopPropagation();
                            onOpen(r.id);
                          }}
                        >
                          {r.project_name}
                        </button>
                      </TableCell>
                      <TableCell className="max-w-48 truncate font-mono text-caption text-fg-muted">{r.file_path ?? "—"}</TableCell>
                      <TableCell>
                        <Badge variant="secondary">{r.language}</Badge>
                      </TableCell>
                      <TableCell className="text-right">
                        <Badge variant="secondary" className={scoreBadgeClass(r.overall_score)}>
                          {formatScore(r.overall_score)}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-body-sm text-fg-muted">{formatDateTime(r.created_at)}</TableCell>
                      <TableCell>
                        {source && (
                          <a
                            href={source}
                            target="_blank"
                            rel={EXTERNAL_LINK_REL}
                            onClick={(e) => e.stopPropagation()}
                            aria-label={`Open source of ${r.project_name} in a new tab`}
                            className="text-fg-muted hover:text-primary-text"
                          >
                            <ExternalLink className="h-4 w-4" />
                          </a>
                        )}
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
            <div className="mt-4 flex items-center justify-between text-body-sm text-fg-muted">
              <span>
                Page {page + 1} of {pages}
              </span>
              <div className="flex gap-2">
                <Button variant="outline" size="sm" className="border-line" disabled={page === 0} onClick={() => onPage(page - 1)}>
                  <ChevronLeft className="h-4 w-4" /> Previous
                </Button>
                <Button variant="outline" size="sm" className="border-line" disabled={page + 1 >= pages} onClick={() => onPage(page + 1)}>
                  Next <ChevronRight className="h-4 w-4" />
                </Button>
              </div>
            </div>
          </>
        )}
      </CardContent>
    </Card>
  );
}
