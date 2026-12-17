# Refactoring Report

**Baseline:** commit `991df45` (clean tree)
**Date:** 2026-12-17

See `ARCHITECTURE.md` for the resulting structure and `SECURITY_AUDIT.md` for the full findings table.

## 1. Files

**Created (frontend logic, `.ts`):**
- `types/api.ts`, `types/index.ts`
- `constants/index.ts`
- `lib/config/env.ts`
- `lib/security/token.ts`, `lib/security/url.ts`
- `lib/errors/api-error.ts`
- `lib/validation/auth.ts`, `lib/validation/review.ts`
- `lib/filters/review-filters.ts`
- `lib/charts/scales.ts`
- `services/http.client.ts`, `services/auth.service.ts`, `services/reviews.service.ts`
- `hooks/useAuth.ts`, `useAuthForms.ts`, `useDashboardData.ts`, `useFilterDraft.ts`, `useReviewDetail.ts`, `useReviewActions.ts`, `useUi.ts`
- `utils/formatters.ts`, `utils/score.ts`, `utils/feedback.ts`, `utils/download.ts`

**Created (frontend presentation, `.tsx`), split out of the 774-line dashboard page:**
- `components/dashboard/dashboard-nav.tsx`
- `filters-bar.tsx`
- `summary-tiles.tsx`
- `charts-grid.tsx`
- `projects-card.tsx`
- `recommendations-card.tsx`
- `reviews-table.tsx`
- `new-review-form.tsx`

**Created (backend):**
- `app/core/errors.py`
- `app/core/request_context.py`
- `tests/test_hardening.py` (14 tests)

**Created (docs):**
- `SECURITY_AUDIT.md`
- `ARCHITECTURE.md`
- `REFACTORING_REPORT.md`

**Modified:**
- **Frontend pages:** `app/dashboard/page.tsx` (774 → 130 lines), `app/login/page.tsx`, `app/register/page.tsx`, `app/page.tsx`.
- **Frontend components:** `components/dashboard/charts.tsx`, `review-detail.tsx`, `components/auth/redirect-if-signed-in.tsx`.
- **Frontend config:** `next.config.ts`.
- **Backend:** `app/main.py`, `app/api/v1/api.py`, `app/core/config.py`, `app/core/database.py`, `app/core/logging.py`.
- **Config and tests:** `env.example`, `tests/test_security.py`. In the two production-config tests I only added `ALLOWED_HOSTS`, which the new fail-closed rule requires.

**Removed:**
- `frontend/src/lib/api.ts`. Its contents moved into `types/`, `services/` and `lib/`, and nothing imports it any more.

**No UI or URL changes.** Before-and-after screenshots of the dashboard match.

## 2. Logic moved out of TSX

| Was in | Function / logic | Now in |
|---|---|---|
| `dashboard/page.tsx` | auth check and redirect (`getToken`, `router.replace`) | `hooks/useAuth.ts` → `useRequireAuth` |
| | 401 handling (`onAuthError`) | `services/http.client.ts` (clears the token) + `useRequireAuth` (redirects) |
| | filter debounce, draft vs applied | `hooks/useFilterDraft.ts` |
| | stats + page fetching, loading key | `hooks/useDashboardData.ts` (now with `AbortController`) |
| | `exportCsv` | `hooks/useReviewActions.ts` → `useCsvExport` + `services/reviews.service.ts` → `exportReviewsCsv` + `utils/download.ts` → `saveBlob` |
| | `onSubmit` (review payload, error handling) | `useNewReviewForm` + `lib/validation/review.ts` → `validateNewReview` + `submitReview` |
| | score-band parsing, issue-category rows | `lib/filters/review-filters.ts` → `scoreBandFilter`; `utils/feedback.ts` → `issuesByCategoryRows`, `hasAnyIssues` |
| `review-detail.tsx` | detail and similar fetching | `hooks/useReviewDetail.ts` |
| | `safeHref` | `lib/security/url.ts` |
| | issue normalisation and grouping, doc links | `utils/feedback.ts` → `normalizeIssues`, `groupIssuesByCategory`, `documentationLinks` |
| | `scoreBadgeClass`, severity styles | `utils/score.ts` → `scoreTone`, `scoreBadgeClass`, `severityBadgeClass` |
| | clipboard + timeout | `hooks/useUi.ts` → `useCopyToClipboard` |
| | date, percent and line-number formatting | `utils/formatters.ts` |
| `charts.tsx` | `useWidth` (`ResizeObserver`) | `hooks/useUi.ts` → `useElementWidth` |
| | time scale, y-scale, paths, ticks | `lib/charts/scales.ts` → `lineGeometry` |
| | nearest-point and arrow-key stepping | `lib/charts/scales.ts` → `nearestIndex`, `stepIndex`; `hooks/useUi.ts` → `useChartCursor` |
| | bar width, tooltip clamping | `lib/charts/scales.ts` → `barPercent`, `tooltipLeft` |
| `login/page.tsx` | raw `fetch` to `/auth/login`, error parsing | `services/auth.service.ts` → `login`; `hooks/useAuthForms.ts` → `useLoginForm`; `lib/validation/auth.ts` → `validateLogin` |
| `register/page.tsx` | payload building, API call | `auth.service.ts` → `register`; `useRegisterForm`; `validateRegistration` |
| `lib/api.ts` | token functions | `lib/security/token.ts` (adds a cross-tab subscription and expiry check) |
| | `apiFetch`, `apiFetchPage`, `ApiError` | `services/http.client.ts`, `lib/errors/api-error.ts` |
| | `filterQuery`, `EMPTY_FILTERS` | `lib/filters/review-filters.ts` |
| | `API_URL` | `lib/config/env.ts` (validated) |
| | all types | `types/api.ts` |

## 3. Security vulnerabilities found

Thirteen were fixed and six remain (counts include the second pass, §10):
- **Fixed:** 2 High, 4 Medium and 7 Low.
- **Remaining:** 1 Medium and 5 Low.

The most important new finding: **submitted values, including passwords that failed validation, were written to the server log**, because `get_db` logged every request exception as a "Database session error".

## 4. Security improvements implemented

**Backend:**
- Consistent error responses: 5xx responses carry no internals, and 422 responses don't echo submitted values.
- `X-Request-ID` on every response and log line. Client-supplied IDs are validated.
- Log redaction of tokens, passwords, secrets and URL credentials.
- Production refuses to start with wildcard `ALLOWED_HOSTS`.
- Emails matched case-insensitively.
- `get_db` no longer logs request errors.

**Frontend:**
- CSP plus security headers.
- `X-Powered-By` removed and production source maps off.
- One fetch wrapper with `credentials: "omit"` and `no-store`.
- Every 401 signs the user out.
- Expired tokens are dropped.
- Error messages are safe to show.
- Client validation mirrors the API's rules.
- `safeHref` on every external link.
- API base URL validated at startup.
- Path IDs validated before being put in URLs.
- The CSV filename from the server is accepted only if it's a plain file name.

**Tooling:** `pip-audit` installed in the venv; `setuptools` upgraded there (it had 3 advisories).

## 5. Remaining risks

See `SECURITY_AUDIT.md` §3. The main one is the JWT in `localStorage` together with a CSP that has to allow `'unsafe-inline'` scripts.

## 6. Performance (measured)

**Setup:**
- Production build, headless Chromium, the same 25-review dataset and the same script.
- 3 runs each.
- The chart render counter was a temporary `console.count`, removed after measuring.

| Metric | Before | After | Change |
|---|---|---|---|
| `/dashboard` first-load JS (uncompressed, chunks referenced by the page) | 764 KB | 651 KB | −113 KB (−15%) |
| Chart re-renders while typing 7 characters in search | 9 | 1 | −89% |
| API requests after typing (debounced) | 2 | 2 | unchanged |
| Dashboard load to first chart (median of 3, local) | 166 ms | 93 ms | faster, but local timing is noisy |
| `/login`, `/register` first-load JS | 621 / 622 KB | 626 / 626 KB | +4–5 KB (client validation modules) |

**Causes:**
- **Smaller bundle:** the review detail panel and the submit form (with Base UI `Select`) load on demand via `next/dynamic`.
- **Fewer re-renders:**
  - filter edits stay local to `FiltersBar` until debounced;
  - `ChartsGrid` is memoised;
  - chart data is built with `useMemo`.
- **Stale requests aborted:** `AbortController` cancels outdated requests, so a slow response can't overwrite a newer one. This is a correctness fix that also saves work.

## 7. Test results

| Check | Result |
|---|---|
| `pytest -W error::DeprecationWarning` | 111 passed. It was 93 before; added 18 in `test_hardening.py`. |
| Live API boundary checks (curl): other users' data, missing or forged tokens, role escalation, `javascript:` URL, SQL-ish search, 422 echo, evil-origin CORS, DELETE method, error envelope | 13 of 13 as expected |
| End-to-end browser flows (register, validation, login, logout, wrong password, email in a different case, redirects, Home, submit review, detail, invalid or expired token) | 16 of 16 pass |
| Dashboard features (filters, CSV, detail, similar, table view) | pass |
| CSP violations or console errors (production build and `next dev`) | none |
| `pip-audit` (requirements and venv), `pnpm audit` | no known vulnerabilities |
| Secrets in the client bundle | none. Only `NEXT_PUBLIC_API_URL` is exposed. |

## 8. Build results

| Check | Result |
|---|---|
| `tsc --noEmit` (strict) | pass, no `any` added |
| `pnpm lint` | pass |
| `pnpm build` | pass; all routes still prerendered as static |
| Broken imports / cycles (51 modules) | 0 / 0 |
| `flake8` on new and changed backend modules | clean, apart from existing whitespace warnings in older files |

## 9. Recommendations

1. Move the token to an `HttpOnly; Secure; SameSite=Strict` cookie with CSRF protection. That allows removing `'unsafe-inline'` from `script-src`, or adopting a hash-based CSP once Next.js SRI is stable.
2. Add a "Log out everywhere" button that calls the new `POST /auth/logout-all`, and bump `token_version` in any future password-change endpoint. Consider refresh-token rotation.
3. Run Redis in production for shared rate limits and cache; deploy behind TLS with `ENVIRONMENT=production`, real `ALLOWED_HOSTS` and `ALLOWED_ORIGINS`.
4. Add frontend unit tests for the pure modules (`lib/`, `utils/`, `services/` with a mocked fetch). They have no React dependency and are easy to test.
5. Add `pip-audit` and `pnpm audit` to CI.
6. Update `driver.mjs` whenever dashboard markup changes; it had drifted from the UI before this pass.

## 10. Second pass (same day): verification and remaining fixes

**Changed:**
- `frontend/src/lib/charts/scales.ts`: new `maxValue()`. The last calculation left in a TSX file (`Math.max(0, ...data)` in `charts.tsx` `BarList`) moved here. Using `reduce` also avoids spreading a large array into the call.
- `app/core/errors.py`: allow-listed CORS headers on unhandled 5xx responses (was audit 3.5).
- `app/models/user.py`, `app/core/auth.py`, `app/api/v1/api.py`: per-user `token_version`, a `ver` claim (`token_claims()`), and `POST /auth/logout-all` (was audit 3.2). It adds a nullable column through the existing additive startup migration; there is no UI change.
- `tests/test_hardening.py`: 4 new tests.
- `.claude/skills/run-ai-code-reviewer/driver.mjs`: the `flow` step had drifted from the UI. That was already true at `991df45`, where the form was also hidden until "New review" was clicked. It now clicks "New review", and its language-picker selectors are scoped to the form.

**Reviewed and left as is:**
- `app/page.tsx` holds only static display copy.
- `api.py` stays one module.
- `/suggest` stays public (documented and rate-limited).

**Results:**
| Check | Result |
|---|---|
| pytest (`-W error::DeprecationWarning`) | 111 passed |
| `tsc --noEmit`, `pnpm lint`, `pnpm build` | pass; all routes static |
| `madge --circular` (via `pnpm dlx`, not installed) | no cycles |
| `pnpm audit`, `pip-audit -r requirements.txt` | no known vulnerabilities |
| Secret grep of `.next/static` and tracked files | none |
| `driver.mjs flow` (production build) | register → form → review: Score 50/100 |
| Browser E2E: public pages, dashboard list, lazy detail panel, search filter, CSV export, revoked / forged / expired token → `/login` | all pass; 0 console errors, 0 CSP violations |
| Live API: other user's review and similar → 404; no token → 401; `role: admin` → 422; DELETE → 405; logout-all preflight from the frontend origin → allowed | as expected |

**Bundle, re-measured:** both builds made fresh in this pass. The figure is the gzip size of all scripts referenced by each prerendered route.
| Route | `991df45` | Now |
|---|---|---|
| `/` | 180.7 KB | 180.8 KB |
| `/login`, `/register` | 196.5 KB | 198.5 KB |
| `/dashboard` | 242.9 KB | 206.8 KB (−15%) |
