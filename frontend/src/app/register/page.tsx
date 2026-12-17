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
import { useRegisterForm } from "@/hooks/useAuthForms";
import { Sparkles } from "lucide-react";

export default function RegisterPage() {
  useRedirectIfSignedIn();
  const { form, setField, error, loading, submit } = useRegisterForm();

  return (
    <div className="min-h-screen bg-surface-page text-fg-default flex items-center justify-center px-6 py-12">
      <Card className="w-full max-w-md border-line bg-surface-card/70">
        <CardHeader className="text-center">
          <div className="flex items-center justify-center gap-2 mb-2">
            <Sparkles className="h-6 w-6 text-primary-text" />
            <span className="text-h4 font-bold">AI Code Reviewer</span>
          </div>
          <CardDescription className="text-fg-muted">
            Create your account
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={submit} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="email">Email</Label>
              <Input
                id="email"
                type="email"
                value={form.email}
                onChange={(e) => setField("email", e.target.value)}
                autoComplete="email"
                maxLength={255}
                required
                className="bg-surface-sunken border-line"
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="username">Username</Label>
              <Input
                id="username"
                value={form.username}
                onChange={(e) => setField("username", e.target.value)}
                autoComplete="username"
                required
                minLength={LIMITS.usernameMin}
                maxLength={LIMITS.usernameMax}
                className="bg-surface-sunken border-line"
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="full_name">Full name (optional)</Label>
              <Input
                id="full_name"
                value={form.full_name}
                onChange={(e) => setField("full_name", e.target.value)}
                autoComplete="name"
                maxLength={255}
                className="bg-surface-sunken border-line"
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="password">Password</Label>
              <Input
                id="password"
                type="password"
                value={form.password}
                onChange={(e) => setField("password", e.target.value)}
                autoComplete="new-password"
                required
                minLength={LIMITS.passwordMin}
                maxLength={LIMITS.passwordMax}
                className="bg-surface-sunken border-line"
              />
            </div>
            {error && <p role="alert" className="text-sm text-danger-text">{error}</p>}
            <Button
              type="submit"
              className="w-full bg-primary hover:bg-primary-hover"
              disabled={loading}
            >
              {loading ? "Creating account..." : "Sign up"}
            </Button>
          </form>
          <p className="mt-6 text-center text-sm text-fg-muted">
            Already have an account?{" "}
            <Link href={ROUTES.login} className="text-primary-text hover:underline">
              Log in
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
