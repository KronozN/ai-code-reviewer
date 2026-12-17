/**
 * Client-side checks for the auth forms. These only give fast feedback:
 * the API enforces the same rules (app/models/user.py) and is the real boundary.
 */
import { LIMITS } from "@/constants";
import type { RegisterInput } from "@/types";

const USERNAME_RE = /^[A-Za-z0-9_.-]+$/;

export type ValidationResult<T> = { ok: true; value: T } | { ok: false; error: string };

export function validateLogin(username: string, password: string): ValidationResult<{ username: string; password: string }> {
  const u = username.trim();
  if (!u) return { ok: false, error: "Enter your username or email." };
  if (!password) return { ok: false, error: "Enter your password." };
  if (password.length > LIMITS.passwordMax) return { ok: false, error: "Incorrect email/username or password" };
  return { ok: true, value: { username: u, password } };
}

export function validateRegistration(input: RegisterInput): ValidationResult<RegisterInput> {
  const value: RegisterInput = {
    email: input.email.trim(),
    username: input.username.trim(),
    full_name: input.full_name.trim(),
    password: input.password,
  };
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.email)) return { ok: false, error: "Enter a valid email address." };
  if (value.username.length < LIMITS.usernameMin || value.username.length > LIMITS.usernameMax) {
    return { ok: false, error: `Username must be ${LIMITS.usernameMin}-${LIMITS.usernameMax} characters.` };
  }
  if (!USERNAME_RE.test(value.username)) {
    return { ok: false, error: "Username may only contain letters, numbers, dots, dashes and underscores." };
  }
  if (value.password.length < LIMITS.passwordMin || value.password.length > LIMITS.passwordMax) {
    return { ok: false, error: `Password must be ${LIMITS.passwordMin}-${LIMITS.passwordMax} characters.` };
  }
  return { ok: true, value };
}
