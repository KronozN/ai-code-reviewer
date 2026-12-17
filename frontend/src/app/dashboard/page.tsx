"use client";

import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import {
  ApiError,
  apiFetch,
  apiFetchPage,
  clearToken,
  downloadCsv,
  EMPTY_FILTERS,
  filterQuery,
  getToken,
  Review,
  ReviewFilters,
  ReviewResult,
  ReviewStats,
} from "@/lib/api";
import { BarList, ChartCard, LineChart } from "@/components/dashboard/charts";
import { ReviewDetailPanel, scoreBadgeClass } from "@/components/dashboard/review-detail";
import {
  Sparkles,
  LogOut,
  Loader2,
  Download,
  RotateCcw,
  Plus,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
} from "lucide-react";

const LANGUAGES = ["python", "javascript", "typescript", "nodejs", "docker", "yaml", "json", "java", "go", "rust", "php", "ruby", "vue"];

const CATEGORY_LABEL: Record<string, string> = {
  security: "Security",
  performance: "Performance",
  code_quality: "Code quality",
  api_integration: "API integration",
  documentation: "Documentation",
};

const PAGE_SIZE = 10;

const noopSubscribe = () => () => {};

const fieldClass =
  "h-9 rounded-md border border-line bg-surface-sunken px-2.5 text-body-sm text-fg-default outline-none focus-visible:border-line-focus focus-visible:ring-2 focus-visible:ring-ring/40";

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

export default function DashboardPage() {
  const router = useRouter();
  // Token lives in localStorage: read it on the client only (server snapshot = signed out)
  const authed = useSyncExternalStore(
    noopSubscribe,
    () => getToken() != null,
    () => false
  );

  // Filters: `draft` follows the inputs, `filters` is what was last applied (debounced)
  const [draft, setDraft] = useState<ReviewFilters>(EMPTY_FILTERS);
  const [filters, setFilters] = useState<ReviewFilters>(EMPTY_FILTERS);
  const [filterError, setFilterError] = useState("");

  const [stats, setStats] = useState<ReviewStats | null>(null);
  const [reviews, setReviews] = useState<Review[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(0);
  const [loadedKey, setLoadedKey] = useState("");
  const [exporting, setExporting] = useState(false);
  const [selected, setSelected] = useState<number | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

  // Submit form
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({
    project_name: "",
    language: "python",
    file_path: "",
    source_url: "",
    code_content: "",
  });
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");
  const detailRef = useRef<HTMLDivElement>(null);

  const onAuthError = useCallback(
    (err: unknown) => {
      if (err instanceof ApiError && err.status === 401) {
        clearToken();
        router.replace("/login");
        return true;
      }
      return false;
    },
    [router]
  );

  useEffect(() => {
    if (!getToken()) router.replace("/login");
  }, [router]);

  // Debounce filter edits (typing in search shouldn't fire a request per key)
  useEffect(() => {
    const t = setTimeout(() => {
      setFilters(draft);
      setPage(0);
    }, 300);
    return () => clearTimeout(t);
  }, [draft]);

  // Load stats + current page whenever filters/page change
  const requestKey = JSON.stringify([filters, page, refreshKey]);
  const loading = loadedKey !== requestKey;
  useEffect(() => {
    if (!authed) return;
    let cancelled = false;
    Promise.all([
      apiFetch<ReviewStats>(`/api/v1/reviews/stats?${filterQuery(filters)}`),
      apiFetchPage<Review[]>(
        `/api/v1/reviews?${filterQuery(filters, { limit: PAGE_SIZE, offset: page * PAGE_SIZE })}`
      ),
    ])
      .then(([s, { items, total }]) => {
        if (cancelled) return;
        setStats(s);
        setReviews(items);
        setTotal(total);
        setFilterError("");
      })
      .catch((err) => {
        if (cancelled || onAuthError(err)) return;
        setFilterError(err instanceof Error ? err.message : "Could not load reviews");
      })
      .finally(() => !cancelled && setLoadedKey(requestKey));
    return () => {
      cancelled = true;
    };
  }, [authed, filters, page, refreshKey, requestKey, onAuthError]);

  function setFilter<K extends keyof ReviewFilters>(key: K, value: ReviewFilters[K]) {
    setDraft((d) => ({ ...d, [key]: value }));
  }

  function applyNow(next: Partial<ReviewFilters>) {
    const merged = { ...draft, ...next };
    setDraft(merged);
    setFilters(merged);
    setPage(0);
  }

  function openReview(id: number) {
    setSelected(id);
    requestAnimationFrame(() =>
      detailRef.current?.scrollIntoView({ behavior: "smooth", block: "start" })
    );
  }

  async function exportCsv() {
    setExporting(true);
    try {
      await downloadCsv(filters);
    } catch (err) {
      if (!onAuthError(err)) setFilterError(err instanceof Error ? err.message : "Export failed");
    } finally {
      setExporting(false);
    }
  }

  function logout() {
    clearToken();
    router.push("/login");
  }

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitError("");
    setSubmitting(true);
    try {
      const data = await apiFetch<ReviewResult>("/api/v1/review", {
        method: "POST",
        body: JSON.stringify({
          project_name: form.project_name,
          language: form.language,
          file_path: form.file_path || undefined,
          source_url: form.source_url || undefined,
          code_content: form.code_content,
        }),
      });
      setShowForm(false);
      setForm((f) => ({ ...f, file_path: "", source_url: "", code_content: "" }));
      setRefreshKey((k) => k + 1);
      openReview(data.review_id);
    } catch (err) {
      if (!onAuthError(err)) setSubmitError(err instanceof Error ? err.message : "Review failed");
    } finally {
      setSubmitting(false);
    }
  }

  if (!authed) return null;

  const hasFilters = JSON.stringify(draft) !== JSON.stringify(EMPTY_FILTERS);
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const empty = (stats?.total_reviews ?? 0) === 0;

  return (
    <div className="min-h-screen bg-surface-page text-fg-default">
      <nav className="border-b border-line/60">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
          <Link href="/dashboard" className="flex items-center gap-2 font-bold">
            <Sparkles className="h-5 w-5 text-primary-text" />
            AI Code Reviewer
          </Link>
          <div className="flex items-center gap-3">
            <Link
              href="/dashboard"
              aria-current="page"
              className={buttonVariants({ variant: "ghost", size: "sm" })}
            >
              Home
            </Link>
            <Button variant="ghost" size="sm" onClick={logout} className="text-fg-secondary">
              <LogOut className="mr-2 h-4 w-4" /> Log out
            </Button>
          </div>
        </div>
      </nav>

      <main className="mx-auto max-w-7xl space-y-8 px-6 py-8">
        <header className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="text-h2">Dashboard</h1>
            <p className="text-body-sm text-fg-muted">
              Your projects, code quality and review history.
            </p>
          </div>
          <div className="flex gap-2">
            <Button
              variant="outline"
              onClick={exportCsv}
              disabled={exporting || total === 0}
              className="border-line"
            >
              {exporting ? (
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              ) : (
                <Download className="mr-2 h-4 w-4" />
              )}
              Download CSV
            </Button>
            <Button onClick={() => setShowForm((v) => !v)} className="bg-primary hover:bg-primary-hover">
              <Plus className="mr-2 h-4 w-4" /> New review
            </Button>
          </div>
        </header>

        {/* Submit form */}
        {showForm && (
          <Card className="border-line bg-surface-card/60">
            <CardHeader>
              <CardTitle>Submit code for review</CardTitle>
              <CardDescription className="text-fg-muted">
                Paste a file or snippet. The AI checks security, performance and API usage.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={onSubmit} className="space-y-4">
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                  <div className="space-y-2">
                    <Label htmlFor="project_name">Project name</Label>
                    <Input
                      id="project_name"
                      value={form.project_name}
                      onChange={(e) => setForm({ ...form, project_name: e.target.value })}
                      placeholder="my-api-service"
                      list="project-names"
                      required
                      className="border-line bg-surface-sunken"
                    />
                    <datalist id="project-names">
                      {stats?.projects.map((p) => <option key={p.project_name} value={p.project_name} />)}
                    </datalist>
                  </div>
                  <div className="space-y-2">
                    <Label>Language</Label>
                    <Select value={form.language} onValueChange={(v) => v && setForm({ ...form, language: v })}>
                      <SelectTrigger className="border-line bg-surface-sunken">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {LANGUAGES.map((l) => (
                          <SelectItem key={l} value={l}>
                            {l}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="file_path">File path (optional)</Label>
                    <Input
                      id="file_path"
                      value={form.file_path}
                      onChange={(e) => setForm({ ...form, file_path: e.target.value })}
                      placeholder="src/client.py"
                      className="border-line bg-surface-sunken"
                    />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="source_url">Link to code (optional)</Label>
                    <Input
                      id="source_url"
                      type="url"
                      value={form.source_url}
                      onChange={(e) => setForm({ ...form, source_url: e.target.value })}
                      placeholder="https://github.com/org/repo/blob/main/src/client.py"
                      pattern="https?://.+"
                      className="border-line bg-surface-sunken"
                    />
                  </div>
                </div>
                <div className="space-y-2">
                  <Label htmlFor="code_content">Code</Label>
                  <Textarea
                    id="code_content"
                    value={form.code_content}
                    onChange={(e) => setForm({ ...form, code_content: e.target.value })}
                    placeholder="Paste your code here..."
                    required
                    rows={10}
                    className="border-line bg-surface-sunken font-mono text-sm"
                  />
                </div>
                {submitError && <p className="text-body-sm text-danger-text">{submitError}</p>}
                <Button type="submit" disabled={submitting} className="bg-primary hover:bg-primary-hover">
                  {submitting ? (
                    <>
                      <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                      Analyzing… (can take ~30s)
                    </>
                  ) : (
                    "Run AI review"
                  )}
                </Button>
              </form>
            </CardContent>
          </Card>
        )}

        {/* Filters: one row above everything they affect */}
        <section aria-label="Filters" className="rounded-xl border border-line bg-surface-card/40 p-4">
          <div className="flex flex-wrap items-end gap-3">
            <div className="flex min-w-48 flex-1 flex-col gap-1">
              <label htmlFor="f-q" className="text-caption text-fg-muted">Search</label>
              <input
                id="f-q"
                type="search"
                value={draft.q}
                onChange={(e) => setFilter("q", e.target.value)}
                placeholder="Project or file path"
                maxLength={100}
                className={fieldClass}
              />
            </div>
            <div className="flex flex-col gap-1">
              <label htmlFor="f-project" className="text-caption text-fg-muted">Project</label>
              <select
                id="f-project"
                value={draft.project}
                onChange={(e) => applyNow({ project: e.target.value })}
                className={`${fieldClass} max-w-48`}
              >
                <option value="">All projects</option>
                {/* keep the selected project listed even when other filters hide it */}
                {draft.project && !stats?.projects.some((p) => p.project_name === draft.project) && (
                  <option value={draft.project}>{draft.project}</option>
                )}
                {stats?.projects.map((p) => (
                  <option key={p.project_name} value={p.project_name}>{p.project_name}</option>
                ))}
              </select>
            </div>
            <div className="flex flex-col gap-1">
              <label htmlFor="f-lang" className="text-caption text-fg-muted">Language</label>
              <select
                id="f-lang"
                value={draft.language}
                onChange={(e) => applyNow({ language: e.target.value })}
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
                  onChange={(e) => setFilter("date_from", e.target.value)}
                  className={fieldClass}
                />
                <span className="text-fg-subtle">–</span>
                <input
                  type="date"
                  aria-label="To date"
                  value={draft.date_to}
                  min={draft.date_from || undefined}
                  onChange={(e) => setFilter("date_to", e.target.value)}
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
                  onChange={(e) => setFilter("min_score", e.target.value)}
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
                  onChange={(e) => setFilter("max_score", e.target.value)}
                  placeholder="100"
                  className={`${fieldClass} w-16`}
                />
              </div>
            </fieldset>
            <Button
              variant="ghost"
              size="sm"
              disabled={!hasFilters}
              onClick={() => applyNow(EMPTY_FILTERS)}
              className="h-9 text-fg-secondary"
            >
              <RotateCcw className="mr-1.5 h-3.5 w-3.5" /> Reset
            </Button>
          </div>
          {filterError && <p className="mt-3 text-body-sm text-danger-text">{filterError}</p>}
        </section>

        {/* KPI row */}
        <section aria-label="Summary" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatTile label="Reviews" value={stats?.total_reviews ?? "—"} hint={hasFilters ? "matching filters" : "all time"} />
          <StatTile
            label="Average code quality"
            value={stats?.average_score != null ? `${stats.average_score}/100` : "—"}
          />
          <StatTile label="Projects" value={stats?.project_count ?? "—"} />
          <StatTile label="Need human review" value={stats?.human_review_required ?? "—"} />
        </section>

        {/* Charts */}
        <section aria-label="Charts" className="grid gap-4 lg:grid-cols-2">
          <ChartCard
            title="Code quality over time"
            description="Average review score per day"
            empty={!stats || stats.score_trend.length === 0}
            chart={
              <LineChart
                valueLabel="Average score"
                points={(stats?.score_trend ?? []).map((d) => ({
                  label: d.date,
                  value: d.average_score,
                  detail: `${d.count} review${d.count === 1 ? "" : "s"}`,
                }))}
              />
            }
            table={{
              columns: ["Date", "Average score", "Reviews"],
              rows: (stats?.score_trend ?? []).map((d) => [d.date, d.average_score, d.count]),
            }}
          />
          <ChartCard
            title="Issues by category"
            description="Problems found across the filtered reviews"
            empty={!stats || Object.values(stats.issues_by_category).every((v) => v === 0)}
            chart={
              <BarList
                unit="issues"
                data={Object.entries(stats?.issues_by_category ?? {})
                  .map(([k, v]) => ({ label: CATEGORY_LABEL[k] ?? k, value: v }))
                  .sort((a, b) => b.value - a.value)}
              />
            }
            table={{
              columns: ["Category", "Issues"],
              rows: Object.entries(stats?.issues_by_category ?? {}).map(([k, v]) => [CATEGORY_LABEL[k] ?? k, v]),
            }}
          />
          <ChartCard
            title="Score distribution"
            description="How many reviews fall in each score band"
            empty={empty}
            chart={
              <BarList
                unit="reviews"
                data={Object.entries(stats?.score_distribution ?? {}).map(([band, n]) => {
                  const [min, max] = band.split("-");
                  return { label: band, value: n, onClick: () => applyNow({ min_score: min, max_score: max }) };
                })}
              />
            }
            table={{
              columns: ["Score band", "Reviews"],
              rows: Object.entries(stats?.score_distribution ?? {}),
            }}
          />
          <ChartCard
            title="Reviews by language"
            empty={empty}
            chart={
              <BarList
                unit="reviews"
                data={Object.entries(stats?.by_language ?? {}).map(([l, n]) => ({
                  label: l,
                  value: n,
                  onClick: () => applyNow({ language: l }),
                }))}
              />
            }
            table={{ columns: ["Language", "Reviews"], rows: Object.entries(stats?.by_language ?? {}) }}
          />
        </section>

        <div className="grid gap-4 lg:grid-cols-5">
          {/* Projects */}
          <Card className="border-line bg-surface-card/60 lg:col-span-3">
            <CardHeader>
              <CardTitle>Projects</CardTitle>
              <CardDescription className="text-fg-muted">Select a project to filter the dashboard.</CardDescription>
            </CardHeader>
            <CardContent>
              {empty ? (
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
                    {stats?.projects.map((p) => (
                      <TableRow
                        key={p.project_name}
                        className={`border-line ${draft.project === p.project_name ? "bg-primary-subtle/40" : ""}`}
                      >
                        <TableCell>
                          <button
                            type="button"
                            onClick={() =>
                              applyNow({ project: draft.project === p.project_name ? "" : p.project_name })
                            }
                            className="font-medium text-fg-default hover:text-primary-text hover:underline"
                          >
                            {p.project_name}
                          </button>
                        </TableCell>
                        <TableCell className="text-right tabular-nums">{p.review_count}</TableCell>
                        <TableCell className="text-right">
                          <Badge variant="secondary" className={scoreBadgeClass(p.average_score)}>
                            {p.average_score ?? "—"}
                          </Badge>
                        </TableCell>
                        <TableCell className="text-right text-body-sm text-fg-muted">
                          {new Date(p.last_review_at).toLocaleDateString()}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>

          {/* Recommendations */}
          <Card className="border-line bg-surface-card/60 lg:col-span-2">
            <CardHeader>
              <CardTitle>Top recommendations</CardTitle>
              <CardDescription className="text-fg-muted">Most frequent across the filtered reviews</CardDescription>
            </CardHeader>
            <CardContent>
              {(stats?.top_recommendations.length ?? 0) === 0 ? (
                <p className="py-6 text-center text-body-sm text-fg-subtle">No recommendations yet.</p>
              ) : (
                <ol className="space-y-2">
                  {stats?.top_recommendations.map((r) => (
                    <li
                      key={r.description}
                      className="flex items-start gap-3 rounded-lg border border-line bg-surface-sunken/60 px-3 py-2"
                    >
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
        </div>

        {/* Review detail */}
        <div ref={detailRef} className="scroll-mt-6">
          {selected != null && (
            <ReviewDetailPanel key={selected} reviewId={selected} onClose={() => setSelected(null)} onOpenReview={openReview} />
          )}
        </div>

        {/* Reviews */}
        <Card className="border-line bg-surface-card/60">
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Reviews</CardTitle>
              <CardDescription className="text-fg-muted">
                {total} review{total === 1 ? "" : "s"}
                {hasFilters ? " match your filters" : ""}. Select one to see its details, code and similar code.
              </CardDescription>
            </div>
            {loading && <Loader2 className="h-4 w-4 animate-spin text-fg-muted" aria-label="Loading" />}
          </CardHeader>
          <CardContent>
            {reviews.length === 0 ? (
              <p className="py-6 text-center text-body-sm text-fg-subtle">
                {hasFilters ? "No reviews match these filters." : "No reviews yet. Click “New review” to start."}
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
                    {reviews.map((r) => (
                      <TableRow
                        key={r.id}
                        className={`cursor-pointer border-line hover:bg-surface-raised/40 ${
                          selected === r.id ? "bg-primary-subtle/40" : ""
                        }`}
                        onClick={() => openReview(r.id)}
                      >
                        <TableCell className="font-medium">
                          <button
                            type="button"
                            className="text-left hover:underline"
                            onClick={(e) => {
                              e.stopPropagation();
                              openReview(r.id);
                            }}
                          >
                            {r.project_name}
                          </button>
                        </TableCell>
                        <TableCell className="max-w-48 truncate font-mono text-caption text-fg-muted">
                          {r.file_path ?? "—"}
                        </TableCell>
                        <TableCell>
                          <Badge variant="secondary">{r.language}</Badge>
                        </TableCell>
                        <TableCell className="text-right">
                          <Badge variant="secondary" className={scoreBadgeClass(r.overall_score)}>
                            {r.overall_score ?? "—"}
                          </Badge>
                        </TableCell>
                        <TableCell className="text-body-sm text-fg-muted">
                          {new Date(r.created_at).toLocaleString()}
                        </TableCell>
                        <TableCell>
                          {r.source_url && /^https?:\/\//.test(r.source_url) && (
                            <a
                              href={r.source_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              onClick={(e) => e.stopPropagation()}
                              aria-label={`Open source of ${r.project_name} in a new tab`}
                              className="text-fg-muted hover:text-primary-text"
                            >
                              <ExternalLink className="h-4 w-4" />
                            </a>
                          )}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
                <div className="mt-4 flex items-center justify-between text-body-sm text-fg-muted">
                  <span>
                    Page {page + 1} of {pages}
                  </span>
                  <div className="flex gap-2">
                    <Button
                      variant="outline"
                      size="sm"
                      className="border-line"
                      disabled={page === 0}
                      onClick={() => setPage((p) => p - 1)}
                    >
                      <ChevronLeft className="h-4 w-4" /> Previous
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      className="border-line"
                      disabled={page + 1 >= pages}
                      onClick={() => setPage((p) => p + 1)}
                    >
                      Next <ChevronRight className="h-4 w-4" />
                    </Button>
                  </div>
                </div>
              </>
            )}
          </CardContent>
        </Card>
      </main>
    </div>
  );
}
