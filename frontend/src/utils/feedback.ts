/** Shaping stored AI feedback for display. */
import { CATEGORY_LABEL } from "@/constants";
import type { AiFeedback, FeedbackIssue, ReviewDetail, ReviewStats } from "@/types";
import { safeHref } from "@/lib/security/url";

/** Issues may be stored as plain strings (older reviews) or objects. */
export function normalizeIssues(feedback: AiFeedback | null | undefined): FeedbackIssue[] {
  return (feedback?.feedback?.issues ?? []).map((i) => (typeof i === "string" ? { description: i } : i));
}

export interface IssueGroup {
  category: string;
  label: string;
  issues: FeedbackIssue[];
}

export function groupIssuesByCategory(issues: FeedbackIssue[]): IssueGroup[] {
  const groups = new Map<string, FeedbackIssue[]>();
  for (const issue of issues) {
    const key = issue.category ?? "code_quality";
    const list = groups.get(key);
    if (list) list.push(issue);
    else groups.set(key, [issue]);
  }
  return [...groups].map(([category, list]) => ({
    category,
    label: categoryLabel(category),
    issues: list,
  }));
}

export function categoryLabel(category: string): string {
  return CATEGORY_LABEL[category] ?? category;
}

export interface ExternalLink {
  name: string;
  href: string;
}

/** API documentation links from suggestions, with unsafe URLs dropped. */
export function documentationLinks(detail: ReviewDetail | null): ExternalLink[] {
  return (detail?.api_suggestions ?? []).flatMap((s) => {
    const href = safeHref(s.documentation_url);
    return href ? [{ name: s.api_name, href }] : [];
  });
}

export interface ChartRow {
  label: string;
  value: number;
}

export function issuesByCategoryRows(stats: ReviewStats | null): ChartRow[] {
  return Object.entries(stats?.issues_by_category ?? {})
    .map(([k, v]) => ({ label: categoryLabel(k), value: v }))
    .sort((a, b) => b.value - a.value);
}

export function hasAnyIssues(stats: ReviewStats | null): boolean {
  return Object.values(stats?.issues_by_category ?? {}).some((v) => v > 0);
}
