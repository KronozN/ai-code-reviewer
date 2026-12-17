# Architecture

AI Code Reviewer has two parts:

- **Backend:** a FastAPI service that authenticates users, stores reviews in SQLite (or another SQLAlchemy async database) and runs a local LLM.
- **Frontend:** a Next.js 16 App Router client that calls the API with a Bearer token.

```
Browser ──HTTPS──▶ Next.js (static pages + JS)                 trust: none
   │  Bearer JWT (Authorization header, no cookies)
   ▼
FastAPI  ──▶ auth (JWT verify) ──▶ ownership-scoped queries ──▶ SQLite / SQLAlchemy
   │                                                     └──▶ Redis (optional: cache, rate limits)
   └──▶ AI pipeline: preprocess ▶ LLM (local) ▶ parse ▶ feedback ▶ postprocess
```

**The API is the security boundary.** Everything the frontend does is for convenience and can be bypassed. Authorization, validation, rate limiting and data scoping all happen server-side.

## Backend (`app/`)

| Module | Responsibility |
|---|---|
| `main.py` | App factory, middleware order, router, exception handlers |
| `api/v1/api.py` | HTTP routes: auth, review, reviews (list, stats, export, detail, similar), suggest, versions |
| `models/` | SQLAlchemy tables and Pydantic request/response models, with input validation |
| `core/config.py` | Settings from the environment, with fail-closed production checks (secret key, allowed hosts) |
| `core/auth.py` | Password hashing (Argon2id), JWT creation and verification, `get_current_user` (also checks the token's `ver` against `users.token_version`, so `POST /auth/logout-all` revokes every earlier token) |
| `core/analytics.py` | Review filters, stats, CSV export, code similarity |
| `core/ai_engine.py`, `preprocessor.py`, `feedback_generator.py` | The AI review pipeline |
| `core/cache.py`, `rate_limit.py`, `redis.py` | Caching and rate limits (Redis, falling back to memory) |
| `core/middleware.py` | Body-size cap, API security headers |
| `core/request_context.py` | `X-Request-ID` per request, exposed to logs and errors |
| `core/errors.py` | Consistent error responses: `{detail, error:{code,message,request_id}}` |
| `core/logging.py` | JSON logs in production, readable text in development, redaction of secrets |
| `core/database.py` | Async engine and sessions, additive migrations |

**Middleware order, outermost first:**
1. RequestID
2. BodySizeLimit
3. SecurityHeaders
4. TrustedHost
5. CORS
6. GZip
7. Routes

**Errors:**
- **`HTTPException`:** returns its own message.
- **Validation errors:** sanitised. Values the client sent are never echoed back.
- **Anything else:** a generic 500, with the redacted traceback logged under the request ID.

## Frontend (`frontend/src/`)

TSX files are presentation only. Logic lives in `.ts` modules with one job each. Dependencies point one way: pages and components use hooks, hooks use services and lib modules, and services use the lib modules. The current code has no cycles.

```
app/                      routes (presentation): page.tsx, login/, register/, dashboard/
components/
  ui/                     shadcn/Base UI primitives
  auth/                   RedirectIfSignedIn (for server-rendered pages)
  dashboard/              DashboardNav, FiltersBar, SummaryTiles, ChartsGrid, charts (LineChart, BarList,
                          ChartCard), ProjectsCard, RecommendationsCard, ReviewsTable, ReviewDetailPanel*,
                          NewReviewForm*          (* loaded on demand with next/dynamic)
hooks/                    React state and effects that connect UI to services
  useAuth.ts              useIsSignedIn, useRequireAuth, useRedirectIfSignedIn
  useAuthForms.ts         useLoginForm, useRegisterForm
  useDashboardData.ts     stats + paged reviews, with stale requests aborted
  useFilterDraft.ts       local, debounced filter editing (keystrokes don't re-render the dashboard)
  useReviewDetail.ts      detail + similar reviews
  useReviewActions.ts     useNewReviewForm, useCsvExport
  useUi.ts                useElementWidth, useCopyToClipboard, useChartCursor
services/                 the only code that talks to the API
  http.client.ts          fetch wrapper: base URL, Bearer token, ApiError, 401 → sign-out
  auth.service.ts         login, register, logout
  reviews.service.ts      stats, page, detail, similar, submit, CSV export
lib/
  config/env.ts           validated NEXT_PUBLIC_API_URL (public values only)
  security/token.ts       token storage, cross-tab subscription, expiry read (UX only)
  security/url.ts         safeHref (http(s) only), EXTERNAL_LINK_REL
  errors/api-error.ts     ApiError, safe user-facing messages
  validation/             auth.ts, review.ts: client checks that mirror the API's rules
  filters/review-filters.ts  defaults, comparison, query building (with time zone)
  charts/scales.ts        line/bar geometry, nearest point, keyboard stepping
utils/                    formatters.ts, score.ts (tone → classes), feedback.ts, download.ts
constants/index.ts        LANGUAGES, LIMITS (mirroring the API), ROUTES, page size, debounce
types/                    API request/response types
```

**Conventions:**
- Only `services/http.client.ts` calls `fetch`.
- Only `lib/security/token.ts` touches `localStorage`.
- User-supplied URLs go through `safeHref` before becoming an `href`.
- Errors shown to users go through `errorMessage()`, which never renders raw exception text.
- `next.config.ts` holds the CSP and security headers. `connect-src` is derived from `NEXT_PUBLIC_API_URL`.

## Data flow: filtering the dashboard

1. **Keystroke:** `FiltersBar` updates its local draft through `useFilterDraft`, so only the filter bar re-renders.
2. **After a 300 ms pause:** the page's `applyFilters` runs and the `filters` state changes.
3. **Fetch:** `useDashboardData` aborts the previous request, then calls `fetchReviewStats` and `fetchReviewPage`. `filterQuery` normalises the values and adds the time zone.
4. **API:** `review_filters` validates the query, and `ReviewFilters.apply` adds `user_id == current_user.id` plus bound conditions.
5. **Render:** the results flow into memoised `ChartsGrid`, `SummaryTiles`, `ProjectsCard` and `ReviewsTable`.
