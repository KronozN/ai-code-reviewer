import Link from "next/link";
import { RedirectIfSignedIn } from "@/components/auth/redirect-if-signed-in";
import { API_URL } from "@/lib/api";
import { buttonVariants } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  ShieldCheck,
  Zap,
  Plug,
  Lock,
  ArrowRight,
  Sparkles,
} from "lucide-react";

const features = [
  {
    icon: ShieldCheck,
    title: "Security Analysis",
    description:
      "Flags risky patterns like hardcoded secrets, unsafe HTTP calls, and dangerous functions automatically.",
  },
  {
    icon: Zap,
    title: "Performance Insights",
    description:
      "Surfaces efficiency issues and suggests concrete optimizations with priority scoring.",
  },
  {
    icon: Plug,
    title: "API Version Intelligence",
    description:
      "Detects API usage in your code and recommends supported versions with migration guidance.",
  },
  {
    icon: Lock,
    title: "Self-Hosted & Private",
    description:
      "Runs on open-weight models — your code never leaves your infrastructure.",
  },
];

const endpoints = [
  { method: "POST", path: "/api/v1/review", desc: "Submit code for AI-powered review" },
  { method: "GET", path: "/api/v1/reviews", desc: "List your code reviews" },
  { method: "POST", path: "/api/v1/suggest", desc: "Get API version suggestions" },
  { method: "GET", path: "/api/v1/versions", desc: "Browse known API versions" },
  { method: "POST", path: "/api/v1/auth/register", desc: "Create an account" },
  { method: "POST", path: "/api/v1/auth/login", desc: "Log in and get a token" },
];

export default function Home() {
  return (
    <div className="min-h-screen bg-surface-page text-fg-default">
      <RedirectIfSignedIn />
      {/* Nav */}
      <nav className="mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
        <div className="flex items-center gap-2 text-title font-bold">
          <Sparkles className="h-5 w-5 text-primary-text" />
          AI Code Reviewer
        </div>
        <div className="flex items-center gap-3">
          <Link
            href="/login"
            className={buttonVariants({ variant: "ghost" }) + " text-fg-secondary"}
          >
            Log in
          </Link>
          <Link
            href="/register"
            className={buttonVariants({ variant: "default" }) +
              " bg-primary hover:bg-primary-hover"}
          >
            Get started
          </Link>
        </div>
      </nav>

      {/* Hero */}
      <section className="mx-auto max-w-4xl px-6 pt-20 pb-16 text-center">
        <Badge className="mb-6 border-primary-tint/40 bg-primary-tint/10 text-primary-text">
          AI-Powered Code Intelligence
        </Badge>
        <h1 className="text-h1 md:text-display bg-brand-gradient bg-clip-text text-transparent">
          Review code before it ships
        </h1>
        <p className="mt-6 text-body-lg text-fg-muted max-w-2xl mx-auto">
          Catch security flaws, performance bottlenecks, and outdated API usage
          in seconds. Powered by open-source language models running entirely
          on your infrastructure.
        </p>
        <div className="mt-10 flex items-center justify-center gap-4">
          <Link
            href="/register"
            className={buttonVariants({ size: "lg" }) +
              " bg-primary hover:bg-primary-hover"}
          >
            Start reviewing <ArrowRight className="ml-2 h-4 w-4" />
          </Link>
          <a
            href={`${API_URL}/docs`}
            target="_blank"
            rel="noreferrer"
            className={buttonVariants({ variant: "outline", size: "lg" }) +
              " border-line-strong text-fg-default hover:bg-surface-raised"}
          >
            API Docs
          </a>
        </div>
      </section>

      {/* Features */}
      <section className="mx-auto max-w-6xl px-6 pb-20">
        <h2 className="text-h2 mb-2">Why teams choose it</h2>
        <p className="text-fg-muted mb-8">
          First-pass review in seconds, so humans focus on what matters.
        </p>
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {features.map((f) => (
            <Card
              key={f.title}
              className="border-line bg-surface-card/60 backdrop-blur hover:border-primary-tint/50 transition-colors"
            >
              <CardHeader>
                <f.icon className="h-8 w-8 text-primary-text mb-2" />
                <CardTitle className="text-base">{f.title}</CardTitle>
              </CardHeader>
              <CardContent>
                <CardDescription className="text-fg-muted leading-relaxed">
                  {f.description}
                </CardDescription>
              </CardContent>
            </Card>
          ))}
        </div>
      </section>

      {/* Endpoints */}
      <section className="mx-auto max-w-6xl px-6 pb-24">
        <h2 className="text-h2 mb-2">API Endpoints</h2>
        <p className="text-fg-muted mb-8">
          Full interactive documentation at{" "}
          <a
            href={`${API_URL}/docs`}
            className="text-primary-text hover:underline"
            target="_blank"
            rel="noreferrer"
          >
            localhost:8000/docs
          </a>
        </p>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {endpoints.map((e) => (
            <a
              key={e.path}
              href={`${API_URL}/docs`}
              target="_blank"
              rel="noreferrer"
              className="flex items-center gap-3 rounded-xl border border-line bg-surface-card/60 px-4 py-3 hover:border-primary-tint/50 hover:bg-primary-tint/5 transition-colors"
            >
              <Badge
                variant="secondary"
                className={
                  e.method === "POST"
                    ? "bg-success-subtle text-success-text"
                    : "bg-info-subtle text-info-text"
                }
              >
                {e.method}
              </Badge>
              <div className="min-w-0">
                <div className="font-mono text-sm truncate">{e.path}</div>
                <div className="text-xs text-fg-subtle truncate">{e.desc}</div>
              </div>
            </a>
          ))}
        </div>
      </section>

      <footer className="border-t border-line/60 py-8 text-center text-sm text-fg-subtle">
        AI Code Reviewer · Open source under the MIT License
      </footer>
    </div>
  );
}
