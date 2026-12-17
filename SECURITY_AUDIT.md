# Security Audit

**Scope:** FastAPI backend (`app/`) and Next.js frontend (`frontend/`)
**Date:** 2026-12-17
**Baseline commit:** `991df45`

**Trust boundary.** The browser is untrusted. The FastAPI API is the only security boundary: it authenticates every protected request, checks ownership on every query, and validates every input. The frontend's checks (auth guards, form validation, `safeHref`) exist for UX and defence in depth only.

**Data access.** There is no Supabase, and the browser has no direct database access. SQLite/SQLAlchemy is reached only through the API, so Row Level Security doesn't apply. Ownership is enforced in every query (`CodeReview.user_id == current_user.id`).

Severity follows impact × likelihood for this app: a self-hosted, multi-user code-review service.

## 1. Findings fixed in this refactor

| Vulnerability | Severity | Affected file | Attack surface | Root cause | Remediation | Verification | Status |
|---|---|---|---|---|---|---|---|
| Submitted values written to server logs, including passwords that failed validation | High | `app/core/database.py` (`get_db`) | Logging / data at rest | `get_db`'s `except Exception` caught every request error, including Pydantic `RequestValidationError`, and logged `f"Database session error: {e}"`. Pydantic error text includes each rejected `input`. | `get_db` now logs only the exception *type*, and only for `SQLAlchemyError`. Other errors still roll back but aren't logged there. A redacting log filter covers everything else (next row). | `test_validation_errors_never_echo_submitted_values` checks the 422 body and captured logs. Live: grep for submitted passwords in the API log returned 0. | Fixed |
| No redaction in logs: tokens, passwords and URL credentials could appear in messages or tracebacks | Medium | `app/core/logging.py` | Logging | Messages were f-strings of raw exception text, with no filter. | `RedactingFilter` on the handler scrubs Bearer tokens, JWTs, `password=`/`token=`/`secret=`/`api_key=` values and `user:pass@` in URLs, in both messages and tracebacks. | `test_redact_scrubs_secrets` (5 cases), `test_redacting_filter_scrubs_messages_and_tracebacks` | Fixed |
| 422 responses echoed rejected input values back | Medium | FastAPI default handler (now `app/core/errors.py`) | API responses | Pydantic validation errors include `input` and `ctx`. | `sanitize_validation_errors` keeps only `type`, `loc` and `msg`. | `test_validation_errors_never_echo_submitted_values`; live check echoed the value 0 times | Fixed |
| Inconsistent error responses with no correlation ID: unhandled errors returned plain text and couldn't be traced | Medium | `app/main.py` | API / observability | No global exception handlers or request IDs. | `app/core/errors.py`: every error now has the same shape, `{detail, error:{code,message,request_id}}`. 5xx responses never carry exception text or tracebacks, which go only to the redacted log. `app/core/request_context.py`: an `X-Request-ID` header on every response; client-supplied IDs are accepted only if they match `^[A-Za-z0-9._-]{8,64}$`. | `test_unhandled_errors_hide_internals`, `test_http_errors_use_the_envelope`, `test_valid_incoming_request_id_is_kept_and_unsafe_one_replaced` (rejects CRLF injection) | Fixed |
| Frontend served with no CSP or security headers; the login token in `localStorage` was exposed to any injected script | High | `frontend/next.config.ts` | Browser / XSS | No `headers()` config. | CSP:<br>• `default-src 'self'`, `object-src 'none'`, `frame-ancestors 'none'`, `base-uri 'self'`, `form-action 'self'`<br>• `connect-src` limited to this site and the API origin, so injected code has nowhere to send a stolen token<br>• no external script origins<br>Other headers: `X-Frame-Options`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`, COOP, and HSTS in production. `X-Powered-By` removed. | `curl -I` shows the headers. Headless browser run of every flow: 0 CSP violations, 0 console errors, on both the production build and `next dev`. | Fixed (see 3.1 for the remaining risk) |
| Backend accepted any `Host` header (`ALLOWED_HOSTS=*`), including in production | Medium | `app/core/config.py`, `env.example` | Host-header poisoning / DNS rebinding | Wildcard default. | Production refuses to start with `*` or an empty list. `env.example` defaults to `localhost,127.0.0.1`. | `test_production_refuses_wildcard_hosts` | Fixed |
| Email login was case-sensitive and duplicate-email checks could be bypassed by case | Low | `app/api/v1/api.py` | Authentication | Exact `==` match on email. | Registration stores emails lowercased. Login and duplicate checks compare `lower(email)` using bound parameters. | `test_email_login_is_case_insensitive`, `test_duplicate_email_detected_regardless_of_case` | Fixed |
| Client showed raw server error text, which could include internal 5xx messages | Low | `frontend/src/lib/api.ts` (removed) | Browser | `throw new Error(body.detail ?? …)` with any body. | `lib/errors/api-error.ts`: 5xx bodies are never shown (generic message instead). Network failures get a generic message. Non-API exceptions are never rendered (`errorMessage(err, fallback)`). | Live: the wrong-password flow shows only the API's generic message | Fixed |
| An expired token kept the user on a broken dashboard until an API call failed | Low | `frontend/src/app/dashboard/page.tsx` | Session handling | Only checked whether a token existed. | `hasUsableToken()` reads `exp` for UX only; the server still verifies the signature. Any 401 clears the token and redirects to login, handled centrally in `services/http.client.ts`. | E2E: an expired token and a forged token both end at `/login` with the token cleared | Fixed |
| Logging used the deprecated `datetime.utcnow()` | Low | `app/core/logging.py` | Maintenance | Python 3.12 deprecation. | `datetime.now(timezone.utc)` | pytest with `-W error::DeprecationWarning` passes | Fixed |
| No way to revoke issued tokens: a stolen token stayed valid until it expired, even after the user logged out | Low | `app/core/auth.py`, `app/models/user.py`, `app/api/v1/api.py` | Session handling | Stateless JWT with no server-side state to check. | `users.token_version` (added by the startup migration). Every token carries it as `ver`; `get_current_user` rejects a token whose `ver` differs. The new `POST /auth/logout-all` (authenticated) bumps it, revoking every earlier token on all devices. Tokens issued before this change have no `ver` and count as version 0, so current sessions keep working. | `test_logout_all_revokes_every_existing_token`, `test_logout_all_requires_authentication`, `test_tokens_without_version_claim_still_work_until_revoked`. Live: after logout-all, the open dashboard redirected to `/login` and cleared the token. Migration tested on a copy of the local DB (25 users). | Fixed (server side; see 3.2) |
| Unhandled 5xx responses had no CORS headers, so the browser reported a network error instead of the safe generic message | Low | `app/core/errors.py` | API / browser | Starlette's outermost error middleware sits outside `CORSMiddleware`. | `unhandled_exception_handler` adds `Access-Control-Allow-Origin` only for origins in `ALLOWED_ORIGINS`, never a wildcard. | `test_unhandled_errors_carry_cors_only_for_allowed_origins` (allowed origin gets the header; `https://evil.example` doesn't) | Fixed |
| Vulnerable `setuptools` 82.0.1 in the dev venv (PYSEC-2026-3447, GHSA-xmj3-9gf7-h52w) | Low | `.venv` (not in `requirements.txt`) | Build tooling | Old build tool in the venv. | Upgraded in the venv to ≥ 84.1.0. | `pip-audit`: no known vulnerabilities | Fixed (local venv) |

## 2. Controls verified (already in place, re-tested)

| Control | Where | Verification (this audit) |
|---|---|---|
| Ownership on every review read (detail, similar, list, stats, CSV) returns 404 for other users' IDs | `app/api/v1/api.py` (`_owned_review`, `ReviewFilters.apply`) | Live: another user got 404 on detail and similar, a stats total of 0 and 0 CSV rows. Covered by pytest. |
| No privilege escalation on registration (`role` refused; `extra="forbid"`) | `app/models/user.py`, `register` | Live: `role: admin` → 422 |
| JWT: HS256/384/512 only; `exp` and `sub` required; `alg=none` rejected | `app/core/auth.py`, `config.py` | Live: forged `alg=none` token → 401 |
| Argon2id password hashing, constant-time login (dummy hash), legacy PBKDF2 upgraded on login | `app/core/auth.py` | pytest |
| Rate limits (per IP and per account on login; per user on review) | `app/core/rate_limit.py` | pytest |
| Parameterised SQL. The one f-string DDL interpolates only model metadata, never input. LIKE wildcards escaped. | `app/core/analytics.py`, `database.py` | Live: `q=' OR 1=1--` matched 0 rows |
| Request body cap (1 MB, 413), code size cap, control characters rejected | `app/core/middleware.py`, models | pytest |
| CORS: allow-list origins, credentials off, GET/POST only | `app/main.py` | Live: evil origin got no `Access-Control-Allow-Origin`; DELETE → 405 |
| CSV formula-injection escaping | `app/core/analytics.py` | pytest |
| `source_url` must be http(s) with no credentials (blocks `javascript:` XSS); the UI re-checks with `safeHref` and uses `rel="noopener noreferrer"` | model + `lib/security/url.ts` | Live: `javascript:` → 422 |
| Unauthenticated endpoints are only `register`, `login`, `/suggest`, `/versions` and `/health`. `/suggest` runs the model but stores nothing and is rate-limited per IP (30/min). | `app/api/v1/api.py` | Route inventory. Live: no token → 401 on `/reviews` and `/auth/logout-all`. |
| No `dangerouslySetInnerHTML`, `innerHTML`, `eval` or `new Function` in the frontend | `frontend/src` | grep: 0 hits |
| No secrets in git or in the client bundle; only `NEXT_PUBLIC_API_URL` is exposed to the browser | repo, `.next/static` | grep of tracked files and the built bundle: 0 hits |
| Dependency vulnerabilities | `requirements.txt`, `pnpm-lock.yaml` | `pip-audit -r requirements.txt`: none. `pnpm audit`: none. |

Not applicable:
- **File uploads:** the app has no upload endpoint; code is submitted as JSON text, capped in size.
- **Command execution:** nothing runs shell commands.
- **Deserialisation:** only `json` and `yaml.safe_load` are used.
- **Cookies and CSRF:** auth is a Bearer header, the browser sends no cookies (`credentials: "omit"`), and CORS credentials are off.

## 3. Remaining risks (requires attention)

| Risk | Severity | Why it remains | Recommendation |
|---|---|---|---|
| 3.1 JWT in `localStorage` | Medium | Chosen in this refactor to keep the auth contract. The CSP greatly reduces XSS, but `script-src` still allows `'unsafe-inline'`, because the App Router's static pages need their inline bootstrap scripts and nonces would force dynamic rendering. | Move to an `HttpOnly; Secure; SameSite=Strict` cookie with CSRF tokens, or a hash/SRI-based strict CSP once Next.js's `experimental.sri` is stable. |
| 3.2 Revocation is server-side only: the UI has no "log out everywhere" button, and there is no password-change endpoint yet | Low | Adding a button changes the UI. Ordinary logout still only forgets the token on this device. | Add a "Log out everywhere" action calling `POST /auth/logout-all`, and bump `token_version` in any future password-change or reset endpoint. Consider short tokens plus a rotating refresh token. |
| 3.3 Registration reveals whether an account exists ("Email or username already registered") | Low | Kept for usability; rate-limited to 10 per minute per IP. | Use a generic response plus email verification if accounts become sensitive. |
| 3.4 Without Redis, rate limits and the cache are per process | Low | The in-memory fallback is meant for development. | Run Redis in production (`REDIS_URL`). |
| 3.6 The local LLM receives user code; prompt injection can skew the review | Low | Code is wrapped as untrusted data and output is normalised and clamped. The model has no tools or privileges. | Keep the model tool-less. Treat AI feedback as advisory. |
| 3.7 No account lockout or MFA | Low | Rate limits throttle guessing but don't lock accounts. | Add MFA for admin roles if any are introduced. |

## 4. How to re-run the checks

```bash
.venv/bin/pytest -q -W error::DeprecationWarning     # 111 tests incl. test_security.py, test_hardening.py, test_dashboard.py
.venv/bin/pip-audit -r requirements.txt
cd frontend && pnpm audit && pnpm exec tsc --noEmit && pnpm lint && pnpm build
grep -rlE 'SECRET_KEY|sk-live|hashed_password' frontend/.next/static   # expect no output
```
