"use client";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useReviewDetail } from "@/hooks/useReviewDetail";
import { useCopyToClipboard } from "@/hooks/useUi";
import { EXTERNAL_LINK_REL, safeHref } from "@/lib/security/url";
import { documentationLinks, groupIssuesByCategory, normalizeIssues } from "@/utils/feedback";
import { formatDate, formatDateTime, formatPercent, formatScore, numberedLines } from "@/utils/formatters";
import { scoreBadgeClass, severityBadgeClass } from "@/utils/score";
import { ExternalLink, FileCode2, Loader2, X, Copy, Check } from "lucide-react";

function ExtLink({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <a
      href={href}
      target="_blank"
      rel={EXTERNAL_LINK_REL}
      className="inline-flex items-center gap-1.5 text-body-sm text-primary-text hover:underline break-all"
    >
      {children}
      <ExternalLink className="h-3.5 w-3.5 shrink-0" aria-hidden />
      <span className="sr-only">(opens in a new tab)</span>
    </a>
  );
}

export function ReviewDetailPanel({
  reviewId,
  onClose,
  onOpenReview,
}: {
  reviewId: number;
  onClose: () => void;
  onOpenReview: (id: number) => void;
}) {
  const { detail, similar, error } = useReviewDetail(reviewId);
  const { copied, copy } = useCopyToClipboard();
  const fb = detail?.ai_feedback;
  const issues = normalizeIssues(fb);
  const groups = groupIssuesByCategory(issues);
  const source = safeHref(detail?.source_url);
  const docLinks = documentationLinks(detail);

  return (
    <Card id="review-detail" className="border-primary-tint/30 bg-surface-card/60 scroll-mt-6">
      <CardHeader className="flex flex-row items-start justify-between gap-4">
        <div className="min-w-0 space-y-1">
          <CardTitle className="flex flex-wrap items-center gap-2">
            {detail ? detail.project_name : `Review #${reviewId}`}
            {detail && (
              <>
                <Badge variant="secondary" className={scoreBadgeClass(detail.overall_score)}>
                  Score {formatScore(detail.overall_score, "/100")}
                </Badge>
                <Badge variant="secondary">{detail.language}</Badge>
                {detail.human_review_required && (
                  <Badge className="bg-secondary-subtle text-secondary-text">Human review advised</Badge>
                )}
              </>
            )}
          </CardTitle>
          {detail && (
            <CardDescription className="text-fg-muted">
              Review #{detail.id} · {formatDateTime(detail.created_at)}
              {detail.file_path && <> · <span className="font-mono">{detail.file_path}</span></>}
            </CardDescription>
          )}
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close review details"
          className="rounded-md p-1 text-fg-muted hover:bg-surface-raised hover:text-fg-default"
        >
          <X className="h-4 w-4" />
        </button>
      </CardHeader>

      <CardContent className="space-y-6">
        {error && <p className="text-body-sm text-danger-text">{error}</p>}
        {!detail && !error && (
          <p className="flex items-center gap-2 text-body-sm text-fg-muted">
            <Loader2 className="h-4 w-4 animate-spin" /> Loading review…
          </p>
        )}

        {detail && (
          <>
            {fb?.summary && <p className="text-body-sm text-fg-secondary">{fb.summary}</p>}

            {/* External links */}
            {(source || docLinks.length > 0) && (
              <section aria-labelledby="links-h" className="space-y-2">
                <h3 id="links-h" className="text-title">Links</h3>
                <ul className="space-y-1.5">
                  {source && (
                    <li className="flex items-center gap-2">
                      <FileCode2 className="h-4 w-4 text-fg-muted" aria-hidden />
                      <ExtLink href={source}>View source code</ExtLink>
                    </li>
                  )}
                  {docLinks.map((l) => (
                    <li key={l.href} className="flex items-center gap-2">
                      <span className="text-caption text-fg-subtle">API docs</span>
                      <ExtLink href={l.href}>{l.name}</ExtLink>
                    </li>
                  ))}
                </ul>
              </section>
            )}

            <div className="grid gap-6 lg:grid-cols-2">
              {/* Code quality: issues by category */}
              <section aria-labelledby="issues-h" className="space-y-3">
                <h3 id="issues-h" className="text-title">Code quality issues ({issues.length})</h3>
                {issues.length === 0 && <p className="text-body-sm text-fg-subtle">No issues reported.</p>}
                {groups.map((group) => (
                  <div key={group.category} className="space-y-2">
                    <h4 className="text-overline uppercase text-fg-muted">{group.label}</h4>
                    <ul className="space-y-2">
                      {group.issues.map((issue, i) => (
                        <li key={i} className="rounded-lg border border-line bg-surface-sunken/60 px-3 py-2 text-body-sm">
                          <div className="flex items-start gap-2">
                            {issue.severity && (
                              <Badge className={`shrink-0 capitalize ${severityBadgeClass(issue.severity)}`}>
                                {issue.severity}
                              </Badge>
                            )}
                            <span className="text-fg-secondary">{issue.description}</span>
                          </div>
                          {issue.suggestion && (
                            <span className="mt-1 block text-caption text-primary-text">→ {issue.suggestion}</span>
                          )}
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </section>

              {/* Recommendations */}
              <section aria-labelledby="recs-h" className="space-y-3">
                <h3 id="recs-h" className="text-title">Recommendations</h3>
                {(fb?.recommendations?.length ?? 0) === 0 && (
                  <p className="text-body-sm text-fg-subtle">No recommendations.</p>
                )}
                <ul className="space-y-2">
                  {fb?.recommendations?.map((r, i) => (
                    <li key={i} className="rounded-lg border border-line bg-surface-sunken/60 px-3 py-2 text-body-sm text-fg-secondary">
                      {r.description}
                      {r.priority && <span className="ml-2 text-caption text-fg-subtle">({r.priority} priority)</span>}
                    </li>
                  ))}
                </ul>
                {(fb?.feedback?.strengths?.length ?? 0) > 0 && (
                  <>
                    <h4 className="text-overline uppercase text-fg-muted pt-2">Strengths</h4>
                    <ul className="list-disc space-y-1 pl-5 text-body-sm text-fg-secondary">
                      {fb?.feedback?.strengths?.map((s, i) => <li key={i}>{s}</li>)}
                    </ul>
                  </>
                )}
              </section>
            </div>

            {/* Code */}
            <section aria-labelledby="code-h" className="space-y-2">
              <div className="flex items-center justify-between">
                <h3 id="code-h" className="text-title">Code</h3>
                <button
                  type="button"
                  onClick={() => copy(detail.code_content)}
                  className="inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-caption text-fg-muted hover:bg-surface-raised hover:text-fg-default"
                >
                  {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                  {copied ? "Copied" : "Copy"}
                </button>
              </div>
              <pre className="max-h-80 overflow-auto rounded-lg border border-line bg-surface-sunken p-3 text-code text-fg-secondary">
                <code>
                  {numberedLines(detail.code_content).map((line) => (
                    <span key={line.n} className="block">
                      <span className="mr-4 inline-block w-8 select-none text-right text-fg-subtle">{line.n}</span>
                      {line.text}
                    </span>
                  ))}
                </code>
              </pre>
            </section>

            {/* Similar code */}
            <section aria-labelledby="similar-h" className="space-y-2">
              <h3 id="similar-h" className="text-title">Similar code in your reviews</h3>
              {similar == null ? (
                <p className="flex items-center gap-2 text-body-sm text-fg-muted">
                  <Loader2 className="h-4 w-4 animate-spin" /> Comparing…
                </p>
              ) : similar.length === 0 ? (
                <p className="text-body-sm text-fg-subtle">No similar code found in your other reviews.</p>
              ) : (
                <ul className="divide-y divide-line rounded-lg border border-line">
                  {similar.map((s) => (
                    <li key={s.id}>
                      <button
                        type="button"
                        onClick={() => onOpenReview(s.id)}
                        className="flex w-full items-center gap-3 px-3 py-2 text-left hover:bg-surface-raised/50"
                      >
                        <span className="w-12 shrink-0 text-body-sm font-semibold tabular-nums text-fg-default">
                          {formatPercent(s.similarity)}
                        </span>
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-body-sm text-fg-default">
                            {s.project_name}
                            {s.file_path && <span className="ml-2 font-mono text-fg-muted">{s.file_path}</span>}
                          </span>
                          <span className="text-caption text-fg-subtle">
                            #{s.id} · {s.language} · {formatDate(s.created_at)}
                          </span>
                        </span>
                        <Badge variant="secondary" className={scoreBadgeClass(s.overall_score)}>
                          {formatScore(s.overall_score)}
                        </Badge>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </>
        )}
      </CardContent>
    </Card>
  );
}
