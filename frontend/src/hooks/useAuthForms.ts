"use client";
/** State and submit handlers for the login and register forms. */
import { useCallback, useState } from "react";
import { useRouter } from "next/navigation";
import { ROUTES } from "@/constants";
import { errorMessage } from "@/lib/errors/api-error";
import { validateLogin, validateRegistration } from "@/lib/validation/auth";
import { login, register } from "@/services/auth.service";
import type { RegisterInput } from "@/types";

export function useLoginForm() {
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const submit = useCallback(
    async (e: React.FormEvent) => {
      e.preventDefault();
      setError("");
      const checked = validateLogin(username, password);
      if (!checked.ok) return setError(checked.error);
      setLoading(true);
      try {
        await login(checked.value.username, checked.value.password);
        router.push(ROUTES.dashboard);
      } catch (err) {
        setError(errorMessage(err, "Login failed"));
      } finally {
        setLoading(false);
      }
    },
    [username, password, router]
  );

  return { username, setUsername, password, setPassword, error, loading, submit };
}

const EMPTY_REGISTRATION: RegisterInput = { email: "", username: "", full_name: "", password: "" };

export function useRegisterForm() {
  const router = useRouter();
  const [form, setForm] = useState<RegisterInput>(EMPTY_REGISTRATION);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const setField = useCallback(<K extends keyof RegisterInput>(field: K, value: RegisterInput[K]) => {
    setForm((f) => ({ ...f, [field]: value }));
  }, []);

  const submit = useCallback(
    async (e: React.FormEvent) => {
      e.preventDefault();
      setError("");
      const checked = validateRegistration(form);
      if (!checked.ok) return setError(checked.error);
      setLoading(true);
      try {
        await register(checked.value);
        router.push(ROUTES.dashboard);
      } catch (err) {
        setError(errorMessage(err, "Registration failed"));
      } finally {
        setLoading(false);
      }
    },
    [form, router]
  );

  return { form, setField, error, loading, submit };
}
