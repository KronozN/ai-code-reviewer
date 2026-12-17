"use client";

import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
} from "@/components/ui/card";
import { LIMITS, ROUTES } from "@/constants";
import { useRedirectIfSignedIn } from "@/hooks/useAuth";
import { useLoginForm } from "@/hooks/useAuthForms";
import { Sparkles } from "lucide-react";

export default function LoginPage() {
  useRedirectIfSignedIn();
  const { username, setUsername, password, setPassword, error, loading, submit } = useLoginForm();

  return (
    <div className="min-h-screen bg-surface-auth text-fg-inverse flex items-center justify-center px-6">
      <Card className="w-full max-w-md border-line bg-surface-auth-card/95">
        <CardHeader className="text-center">
          <div className="flex items-center justify-center gap-2 mb-2">
            <Sparkles className="h-6 w-6 text-primary-text" />
            <span className="text-h4 font-bold text-fg-muted">AI Code Reviewer</span>
          </div>
          <CardDescription className="text-fg-default">
            Log in to your account
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={submit} className="space-y-4 text-fg-default">
            <div className="space-y-2">
              <Label htmlFor="username">Email or username</Label>
              <Input
                id="username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="you@example.com"
                autoComplete="username"
                maxLength={255}
                required
                className="bg-surface-sunken border-line"
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="password">Password</Label>
              <Input
                id="password"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="current-password"
                maxLength={LIMITS.passwordMax}
                required
                className="bg-surface-sunken border-line"
              />
            </div>
            {error && <p role="alert" className="text-sm text-danger-text">{error}</p>}
            <Button
              type="submit"
              className="w-full bg-primary hover:bg-primary-hover"
              disabled={loading}
            >
              {loading ? "Logging in..." : "Log in"}
            </Button>
          </form>
          <p className="mt-6 text-center text-sm text-fg-muted">
            {"Don't have an account?"}{" "}
            <Link href={ROUTES.register} className="text-primary-text hover:underline">
              Sign up
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
