---
name: run-ai-code-reviewer
description: Run, start, build, test, or screenshot the AI Code Reviewer app (FastAPI backend + Next.js frontend). Use to launch both servers, drive the UI headlessly (register, submit a code review, see the score), curl the API, or confirm a change works in the real app.
---

# Run AI Code Reviewer

FastAPI backend on :8000 (SQLite, optional Redis, local HF LLM) + Next.js 16 frontend on :3000.
The agent drives it with **`driver.mjs`**: headless Playwright that registers a user, submits a
review through the dashboard and takes screenshots. The API is driven with `curl`.

All paths are relative to the repo root. `SK=.claude/skills/run-ai-code-reviewer`.
Verified on macOS (arm64): Python 3.11.15, Node 24.3, pnpm 12.x, Playwright 1.66.0.

## Prerequisites (one-time)

```bash
python3.11 -m venv .venv && .venv/bin/pip install -r requirements.txt   # torch 2.15 + SQLAlchemy 2.1 need Python >=3.11
(cd frontend && pnpm install --frozen-lockfile)
(cd .claude/skills/run-ai-code-reviewer && npm install && npx playwright install chromium)
```

**The backend refuses to start without config.** `ENVIRONMENT` defaults to `production`, which
requires a strong `SECRET_KEY`. For local runs either pass `ENVIRONMENT=development` (as the commands
below do) or `cp env.example .env` once. The example file is set up for local SQLite development.

## Start servers (agent path)

Choose the backend mode. **Fast mode** skips the LLM, so a review returns in about 0.1s with
canned fallback feedback. Use it for UI, auth and DB work:

```bash
SK=.claude/skills/run-ai-code-reviewer; mkdir -p $SK/.run
ENVIRONMENT=development LLM_MODEL_NAME=none/offline HF_HUB_OFFLINE=1 nohup .venv/bin/uvicorn app.main:app --port 8000 > $SK/.run/backend.log 2>&1 & echo $! > $SK/.run/backend.pid
(cd frontend && nohup pnpm dev > ../$SK/.run/frontend.log 2>&1 & echo $! > ../$SK/.run/frontend.pid)
for i in $(seq 1 60); do curl -sf -o /dev/null localhost:8000/health && curl -sf -o /dev/null localhost:3000/login && echo up && break; sleep 1; done
```

**Real-LLM mode** (for changes to `app/core/ai_engine.py` / prompt parsing): drop the two LLM env vars
from the uvicorn line (keep `ENVIRONMENT=development`). Qwen2.5-Coder-1.5B loads lazily on the **first** review, which takes about
45–60s on MPS (it downloads about 3 GB if it isn't in `~/.cache/huggingface`).

## Drive the UI

```bash
node .claude/skills/run-ai-code-reviewer/driver.mjs flow            # register → dashboard → review → score
node .claude/skills/run-ai-code-reviewer/driver.mjs shot /dashboard # logged-in screenshot of any route
```

The driver prints one JSON line per step, e.g. `{"step":"reviewed","seconds":0.094,"badge":"Score 50/100"}`,
and ends with `{"ok":true}`, or exits 1 after saving `shots/error.png`.
Screenshots go to `$SK/shots/` (`01-register.png`, `02-dashboard.png`, `03-review-result.png`, `shot_<route>.png`).
**Open the PNG and look at it.** Env knobs: `LANGUAGE=python|typescript|…`, `REVIEW_TIMEOUT_MS`, `OUT`, `FRONTEND`, `API`.

To extend it, add a function next to `flow()` in `driver.mjs`. Selectors: inputs have ids
(`#email #username #password #project_name #file_path #code_content`). The language picker is
`getByRole("combobox")` → `getByRole("option", {name})`.

## Drive the API (curl)

```bash
U=smoke_$RANDOM
curl -s -X POST localhost:8000/api/v1/auth/register -H 'Content-Type: application/json' -d "{\"email\":\"$U@example.com\",\"username\":\"$U\",\"password\":\"password123\"}" > /dev/null
TOKEN=$(curl -s -X POST localhost:8000/api/v1/auth/login -d "username=$U&password=password123" | .venv/bin/python -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')
curl -s -X POST localhost:8000/api/v1/review -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"project_name":"smoke","language":"javascript","code_content":"fetch(\"http://api.example.com\")"}'
curl -s localhost:8000/api/v1/versions
```

Login is **form-encoded** (`OAuth2PasswordRequestForm`), not JSON. Register is JSON.
A review response has `"cached": true` when identical code + language was analysed before.
`GET /api/v1/reviews` is paginated (`?limit=20&offset=0`, max 100).

## Stop

```bash
SK=.claude/skills/run-ai-code-reviewer; kill $(cat $SK/.run/backend.pid) $(cat $SK/.run/frontend.pid)
```

## Test

```bash
.venv/bin/pytest -q                  # 111 tests (test_security, test_hardening, test_dashboard); AI engine mocked
(cd frontend && pnpm lint)           # CI also runs: pnpm build
```

## Human path

`cp env.example .env` once, then `.venv/bin/uvicorn app.main:app --reload` **from the repo root** and `cd frontend && pnpm dev`, then open http://localhost:3000.
`localhost:8000/` only redirects to the frontend. Swagger UI is at `localhost:8000/docs`.

## Gotchas

- **Redis is optional.** Startup logs a `Redis unavailable, continuing without cache` warning. That's expected and harmless.
- **The LLM loads lazily**, inside the first `/review` or `/suggest` request, not at startup. A fast `/health` says nothing about model state. If loading fails, the engine sets `_init_failed` and serves fallback feedback ("AI analysis unavailable", score 50) for the life of the process. Restart uvicorn to retry.
- Fast mode works *because* of that fallback: a bogus `LLM_MODEL_NAME` plus `HF_HUB_OFFLINE=1` fails instantly, with no network wait.
- **The Language select defaults to `python`** whatever code you paste, and the LLM then follows it (it commented on "Python naming conventions" for JS). The driver selects `LANGUAGE` (default `javascript`) explicitly.
- **The language picker is Base UI, not a native `<select>`**, so `page.selectOption` won't work. Click the combobox, then the option.
- **Rate limits are on by default**: 10 auth requests/min per IP, 5 reviews/min per user, 30 `/suggest`/min per IP (429 + `Retry-After`). The driver registers one user per run, so many runs in a minute hit 429; for heavy driving start the backend with `RATE_LIMIT_AUTH_PER_MINUTE=1000 RATE_LIMIT_REVIEW_PER_MINUTE=1000`.
- **Identical reviews are cached** (Redis, else process memory, 24 h) and return in under a second without touching the model. To force a real model run, change the code being reviewed or restart the backend. Fallback results are never cached.
- **CORS only allows `ALLOWED_ORIGINS`** (default `http://localhost:3000`). Serving the frontend on another port needs `ALLOWED_ORIGINS=http://localhost:<port>` on the backend and `NEXT_PUBLIC_API_URL` at frontend build time.
- **Requests over 1 MiB get 413**, and `code_content` over 100,000 chars gets 422 (`MAX_REQUEST_BYTES`, `MAX_CODE_CHARS`).
- **Port 8000 may already be taken** by a developer's own `uvicorn --reload`. `lsof -iTCP:8000 -sTCP:LISTEN` first; if busy, run yours on another port and pass `API=http://localhost:<port>` to the driver.
- **Don't `wait` in the same shell that launched uvicorn with `&`** — `wait` blocks on the server too. `disown` it or poll for the result file instead.
- Auth token is in `localStorage["acr_token"]`. `shot` injects it directly instead of going through the login form.
- The `ai_code_reviewer.db` in the repo root persists across runs (it's gitignored). The driver makes a unique `drv_<ts>` user each run, so there are no collisions.
- Driver uses its own `node_modules` (Playwright 1.66.0, Chromium rev 1259), separate from the frontend's deps.

## Troubleshooting

- `Failed to initialize AI model: We couldn't connect to 'https://huggingface.co'…` in backend.log → expected in fast mode. In real mode the model isn't cached and you're offline.
- `flow` times out waiting for `Score N/100` → the real-LLM first review is slow. Raise `REVIEW_TIMEOUT_MS` or use fast mode.
- `ValidationError ... SECRET_KEY is missing or weak` at startup → no `.env`, so production mode. Add `ENVIRONMENT=development` or `cp env.example .env`.
- `ModuleNotFoundError: No module named 'app'` → uvicorn was started outside the repo root. `cd` to the root first.
