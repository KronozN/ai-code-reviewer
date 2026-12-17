/** Sign-in, registration and sign-out. Token storage is in lib/security/token. */
import { clearToken, setToken } from "@/lib/security/token";
import type { RegisterInput, TokenResponse } from "@/types";
import { postForm, postJson } from "./http.client";

export async function login(username: string, password: string): Promise<TokenResponse> {
  // OAuth2 password flow: form-encoded body, as FastAPI's OAuth2PasswordRequestForm expects
  const data = await postForm<TokenResponse>("/api/v1/auth/login", { username, password }, { auth: false });
  setToken(data.access_token);
  return data;
}

export async function register(input: RegisterInput): Promise<TokenResponse> {
  const data = await postJson<TokenResponse>(
    "/api/v1/auth/register",
    {
      email: input.email,
      username: input.username,
      password: input.password,
      ...(input.full_name ? { full_name: input.full_name } : {}),
    },
    { auth: false }
  );
  setToken(data.access_token);
  return data;
}

/** Stateless JWT: signing out means forgetting the token on this device. */
export function logout(): void {
  clearToken();
}
