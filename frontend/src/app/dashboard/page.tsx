"use client";

import { Fragment, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  apiFetch,
  clearToken,
  getToken,
  Review,
  ReviewResult,
} from "@/lib/api";
import { Sparkles, LogOut, Loader2, ChevronDown, ChevronUp } from "lucide-react";

const LANGUAGES = [
  "python",
  "javascript",
  "typescript",
  "nodejs",
  "docker",
  "yaml",
  "json",
];

export default function DashboardPage() {
  const router = useRouter();
  const [authed, setAuthed] = useState(false);
  const [form, setForm] = useState({
    project_name: "",
    language: "python",
    file_path: "",
    code_content: "",
  });
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState<ReviewResult | null>(null);
  const [error, setError] = useState("");
  const [reviews, setReviews] = useState<Review[]>([]);
  const [expanded, setExpanded] = useState<number | null>(null);

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }
    let cancelled = false;
    apiFetch<Review[]>("/api/v1/reviews")
      .then((data) => {
        if (cancelled) return;
        setReviews(data);
        setAuthed(true);
      })
      .catch(() => router.replace("/login"));
    return () => {
      cancelled = true;
    };
  }, [router]);

  function logout() {
    clearToken();
    router.push("/login");
  }

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setResult(null);
    setSubmitting(true);
    try {
      const data = await apiFetch<ReviewResult>("/api/v1/review", {
        method: "POST",
        body: JSON.stringify({
          project_name: form.project_name,
          language: form.language,
          file_path: form.file_path || undefined,
          code_content: form.code_content,
        }),
      });
      setResult(data);
      apiFetch<Review[]>("/api/v1/reviews").then(setReviews).catch(() => {});
    } catch (err) {
      const message = err instanceof Error ? err.message : "Review failed";
      setError(message);
      if (message.includes("401") || message.includes("credentials")) {
        router.push("/login");
      }
    } finally {
      setSubmitting(false);
    }
  }

  if (!authed) return null;

  const feedback = result?.feedback?.feedback;
  const score = feedback?.overall_score ?? 0;

  return (
    <div className="min-h-screen bg-surface-page text-fg-default">
      <nav className="border-b border-line/60">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <Link href="/" className="flex items-center gap-2 font-bold">
            <Sparkles className="h-5 w-5 text-primary-text" />
            AI Code Reviewer
          </Link>
          <div className="flex items-center gap-3">
            <Link
              href="/"
              className={buttonVariants({ variant: "ghost", size: "sm" })}
            >
              Home
            </Link>
            <Button
              variant="ghost"
              size="sm"
              onClick={logout}
              className="text-fg-secondary"
            >
              <LogOut className="mr-2 h-4 w-4" /> Log out
            </Button>
          </div>
        </div>
      </nav>

      <main className="mx-auto max-w-6xl px-6 py-10 space-y-10">
        {/* Submit form */}
        <Card className="border-line bg-surface-card/60">
          <CardHeader>
            <CardTitle>Submit code for review</CardTitle>
            <CardDescription className="text-fg-muted">
              Paste a file or snippet — the AI analyzes security, performance,
              and API usage.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={onSubmit} className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-3">
                <div className="space-y-2">
                  <Label htmlFor="project_name">Project name</Label>
                  <Input
                    id="project_name"
                    value={form.project_name}
                    onChange={(e) =>
                      setForm({ ...form, project_name: e.target.value })
                    }
                    placeholder="my-api-service"
                    required
                    className="bg-surface-sunken border-line"
                  />
                </div>
                <div className="space-y-2">
                  <Label>Language</Label>
                  <Select
                    value={form.language}
                    onValueChange={(v) => {
                      if (v) setForm({ ...form, language: v });
                    }}
                  >
                    <SelectTrigger className="bg-surface-sunken border-line">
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
                    onChange={(e) =>
                      setForm({ ...form, file_path: e.target.value })
                    }
                    placeholder="src/client.py"
                    className="bg-surface-sunken border-line"
                  />
                </div>
              </div>
              <div className="space-y-2">
                <Label htmlFor="code_content">Code</Label>
                <Textarea
                  id="code_content"
                  value={form.code_content}
                  onChange={(e) =>
                    setForm({ ...form, code_content: e.target.value })
                  }
                  placeholder={"Paste your code here..."}
                  required
                  rows={10}
                  className="bg-surface-sunken border-line font-mono text-sm"
                />
              </div>
              {error && <p className="text-sm text-danger-text">{error}</p>}
              <Button
                type="submit"
                disabled={submitting}
                className="bg-primary hover:bg-primary-hover"
              >
                {submitting ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    Analyzing... (can take ~30s)
                  </>
                ) : (
                  "Run AI review"
                )}
              </Button>
            </form>
          </CardContent>
        </Card>

        {/* Latest result */}
        {result && feedback && (
          <Card className="border-primary-tint/30 bg-surface-card/60">
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle className="flex items-center gap-3">
                  Review #{result.review_id}
                  <Badge
                    variant="secondary"
                    className={
                      score >= 80
                        ? "bg-success-subtle text-success-text"
                        : score >= 60
                          ? "bg-warning-subtle text-warning-text"
                          : "bg-danger-subtle text-danger-text"
                    }
                  >
                    Score {score}/100
                  </Badge>
                  {result.feedback.human_review_required && (
                    <Badge className="bg-secondary-subtle text-secondary-text">
                      Human review advised
                    </Badge>
                  )}
                </CardTitle>
              </div>
              <CardDescription className="text-fg-muted">
                {result.feedback.summary}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-6">
              {(feedback.issues?.length ?? 0) > 0 && (
                <div>
                  <h3 className="text-title mb-2 text-danger-text">Issues</h3>
                  <ul className="space-y-2">
                    {feedback.issues?.map((issue, i: number) => (
                      <li
                        key={i}
                        className="rounded-lg border border-line bg-surface-sunken/60 px-4 py-2 text-sm"
                      >
                        <span className="text-fg-secondary">
                          {typeof issue === "string" ? issue : issue.description}
                        </span>
                        {typeof issue !== "string" && issue.suggestion && (
                          <span className="block text-xs text-primary-text mt-1">
                            → {issue.suggestion}
                          </span>
                        )}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              {(result.feedback.recommendations?.length ?? 0) > 0 && (
                <div>
                  <h3 className="text-title mb-2 text-primary-text">
                    Recommendations
                  </h3>
                  <ul className="space-y-2">
                    {result.feedback.recommendations?.map((r, i: number) => (
                      <li
                        key={i}
                        className="rounded-lg border border-line bg-surface-sunken/60 px-4 py-2 text-sm text-fg-secondary"
                      >
                        {r.description}
                        <span className="ml-2 text-xs text-fg-subtle">
                          ({r.priority} priority)
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              {result.suggestions?.length > 0 && (
                <div>
                  <h3 className="text-title mb-2 text-success-text">
                    API Suggestions
                  </h3>
                  <ul className="space-y-2">
                    {result.suggestions?.map((s, i: number) => (
                      <li
                        key={i}
                        className="rounded-lg border border-line bg-surface-sunken/60 px-4 py-2 text-sm text-fg-secondary"
                      >
                        <span className="font-medium">{s.api_name}</span> →{" "}
                        {s.recommended_version}
                        {s.reasoning && (
                          <span className="block text-xs text-fg-subtle mt-1">
                            {s.reasoning}
                          </span>
                        )}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </CardContent>
          </Card>
        )}

        {/* Reviews table */}
        <Card className="border-line bg-surface-card/60">
          <CardHeader>
            <CardTitle>Your reviews</CardTitle>
            <CardDescription className="text-fg-muted">
              {reviews.length} review{reviews.length === 1 ? "" : "s"}
            </CardDescription>
          </CardHeader>
          <CardContent>
            {reviews.length === 0 ? (
              <p className="text-sm text-fg-subtle py-6 text-center">
                No reviews yet — submit some code above.
              </p>
            ) : (
              <Table>
                <TableHeader>
                  <TableRow className="border-line">
                    <TableHead>Project</TableHead>
                    <TableHead>Language</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>Score</TableHead>
                    <TableHead>Date</TableHead>
                    <TableHead />
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {reviews.map((r) => {
                    const score = r.ai_feedback?.feedback?.overall_score;
                    const isOpen = expanded === r.id;
                    return (
                      <Fragment key={r.id}>
                        <TableRow
                          className="border-line cursor-pointer hover:bg-surface-raised/40"
                          onClick={() => setExpanded(isOpen ? null : r.id)}
                        >
                          <TableCell className="font-medium">
                            {r.project_name}
                          </TableCell>
                          <TableCell>
                            <Badge variant="secondary">{r.language}</Badge>
                          </TableCell>
                          <TableCell>
                            <Badge
                              variant="secondary"
                              className="bg-success-subtle text-success-text"
                            >
                              {r.review_status}
                            </Badge>
                          </TableCell>
                          <TableCell>
                            {score != null ? `${score}/100` : "—"}
                          </TableCell>
                          <TableCell className="text-fg-muted text-sm">
                            {new Date(r.created_at).toLocaleString()}
                          </TableCell>
                          <TableCell>
                            {isOpen ? (
                              <ChevronUp className="h-4 w-4 text-fg-muted" />
                            ) : (
                              <ChevronDown className="h-4 w-4 text-fg-muted" />
                            )}
                          </TableCell>
                        </TableRow>
                        {isOpen && (
                          <TableRow className="border-line">
                            <TableCell colSpan={6} className="bg-surface-sunken/50">
                              <pre className="text-xs text-fg-muted whitespace-pre-wrap max-h-64 overflow-auto p-3">
                                {JSON.stringify(r.ai_feedback, null, 2)}
                              </pre>
                            </TableCell>
                          </TableRow>
                        )}
                      </Fragment>
                    );
                  })}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>
      </main>
    </div>
  );
}
