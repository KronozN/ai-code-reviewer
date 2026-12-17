# AI Code Reviewer

An intelligent code review system designed specifically for API connections, built with FastAPI and powered by open-source language models.

## Features

- **Code Review**: Automated analysis of Node.js, Lambda, and Docker code
- **API Suggestions**: Intelligent recommendations for best API versions and practices
- **Integration Ready**: GitHub/GitLab integration capabilities
- **Multi-language Support**: Specialized analysis for different programming languages
- **Feedback Generation**: Detailed, actionable review comments
- **Version Management**: Track API versions and suggest updates

## Architecture

```
┌────────────────────┐    ┌────────────────────┐    ┌────────────────────┐
│    Input Module    │───▶│   Preprocessing    │───▶│     LLM Engine     │
└────────────────────┘    └────────────────────┘    └────────────────────┘
                                                               │
                                                               ▼
┌────────────────────┐    ┌────────────────────┐    ┌────────────────────┐
│   Postprocessing   │◀───│ Feedback Generator │◀───│  Response Parser   │
└────────────────────┘    └────────────────────┘    └────────────────────┘
```

| Stage | What it does | Code |
|---|---|---|
| Input Module | Accepts code via `POST /api/v1/review` (authenticated) | `app/api/v1/api.py` → `submit_review` |
| Preprocessing | Detects language, cleans code, extracts metadata | `app/core/preprocessor.py` |
| LLM Engine | Builds the review prompt and runs the local model (Qwen2.5-Coder) | `app/core/ai_engine.py` → `_create_analysis_prompt`, `_generate_analysis` |
| Response Parser | Extracts JSON from the model output and normalizes it (score, issues, suggestions, priority); falls back to keyword parsing or a safe default if the output is unusable | `app/core/ai_engine.py` → `_parse_analysis`, `_normalize_analysis`, `_fallback_parsing` |
| Feedback Generator | Turns the parsed analysis into categorized issues, recommendations, and a summary | `app/core/feedback_generator.py` |
| Postprocessing | Adds API version suggestions, saves the review to the database, returns the result | `app/api/v1/api.py` → `submit_review` |

## Quick Start

### Frontend (Next.js + shadcn/ui)

```bash
cd frontend
pnpm install
pnpm dev   # http://localhost:3000
```

### Backend (FastAPI)

1. **Install Dependencies** (Python 3.11+ required by torch 2.15 and SQLAlchemy 2.1; tested on 3.11)
   ```bash
   python3.11 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Set Environment Variables**
   ```bash
   cp env.example .env
   ```
   The example is set up for local development (`ENVIRONMENT=development`, SQLite).
   Without a `.env`, the app assumes production and won't start until `SECRET_KEY` is set.

3. **Run the Application** (from the repo root, not from `app/`)
   ```bash
   uvicorn app.main:app --reload
   ```

4. **Access the API**
   - API Documentation: http://localhost:8000/docs
   - Web Interface: http://localhost:8000

## API Endpoints

- `POST /api/v1/auth/register` - Create an account (returns JWT)
- `POST /api/v1/auth/login` - Log in and get a JWT token
- `POST /api/v1/review` - Submit code for review (requires Bearer token)
- `GET /api/v1/reviews?limit=20&offset=0` - List your reviews, newest first (max 100 per page; total in the `X-Total-Count` header)
- `GET /api/v1/reviews/stats` - Dashboard aggregates: average score, score trend, issues by category, projects, top recommendations
- `GET /api/v1/reviews/export.csv` - Download your reviews as CSV (cells starting with `= + - @` are escaped against formula injection)
- `GET /api/v1/reviews/{review_id}` - One of your reviews, with its code, link and API suggestions
- `GET /api/v1/reviews/{review_id}/similar` - Your other reviews with similar code (token 3-gram Jaccard similarity)

All `/reviews` endpoints need a Bearer token, only ever return your own reviews, and accept the same filters:
`q` (project or file path), `project`, `language`, `date_from` / `date_to` (inclusive, `YYYY-MM-DD`),
`min_score` / `max_score` (0-100) and `tz` (IANA time zone for the date range, e.g. `Australia/Sydney`).
A review can carry an optional `source_url` (http/https only) linking to the code.
- `POST /api/v1/suggest` - Detect external APIs in code and suggest version checks
- `GET /api/v1/versions` - Reference versions for common APIs (last verified December 2026)

Protected endpoints require an `Authorization: Bearer <token>` header obtained from `/api/v1/auth/login`.

## Configuration

The application uses environment variables for configuration. See `env.example` for every option.

## Security

See [SECURITY_AUDIT.md](SECURITY_AUDIT.md) for the full audit and [ARCHITECTURE.md](ARCHITECTURE.md) for the code layout.

- **Errors**: every error response is `{"detail": ..., "error": {"code", "message", "request_id"}}`. Server errors never include internals, and validation errors never echo submitted values. Each response carries an `X-Request-ID` that also appears in the logs.
- **Logs**: JSON in production, text in development; tokens, passwords and URL credentials are redacted.
- **Frontend**: served with a Content-Security-Policy (scripts from this site only, network calls only to the API) and standard security headers.
- **Production**: refuses to start with a weak `SECRET_KEY` or `ALLOWED_HOSTS=*`.
- **Authentication**: passwords hashed with Argon2id (`pwdlib`); older PBKDF2 hashes are upgraded on next login. JWTs (PyJWT) are pinned to the configured HMAC algorithm and must carry `exp` and `sub`.
- **Authorization**: users can only read their own reviews. Others' review IDs return 404. Registration always creates a `developer`.
- **Input validation**: strict request models reject unknown fields, unsupported languages, control characters and oversized input (`MAX_CODE_CHARS`, default 100,000). Request bodies over `MAX_REQUEST_BYTES` (1 MiB) get 413.
- **Rate limiting**: per IP for login/registration and `/suggest`, plus per account for login and per user for reviews (429 with `Retry-After`). Uses Redis when available, process memory otherwise.
- **Model output**: submitted code is passed to the model as untrusted data. The model's JSON is validated, with types checked, scores clamped and lengths bounded, before use.
- **HTTP**: CORS limited to `ALLOWED_ORIGINS`, security headers on every response, HSTS in production, API docs off in production.

**Production checklist**: set `ENVIRONMENT=production`, a random `SECRET_KEY` of at least 32 characters, `ALLOWED_ORIGINS` and `ALLOWED_HOSTS` for your domains, and Redis (`REDIS_URL`) so rate limits and the cache are shared across workers. Behind a reverse proxy, run uvicorn with `--proxy-headers --forwarded-allow-ips=<proxy IP>` so rate limits see real client IPs.

## Performance

- **Non-blocking inference**: model loading and generation run in a worker thread, one at a time, so the API keeps serving other requests during a review.
- **Review cache**: analyses are cached by model + language + code for 24 h, in Redis or a bounded in-process LRU. An identical resubmission skips the model (about 60s down to under 1s). Fallback results are never cached.
- **Database**: indexes on `(user_id, created_at)` for review listing and on `api_suggestions.code_review_id`; missing indexes are added to existing databases at startup.
- **HTTP**: GZip for responses over 1 KB; `/versions` is cacheable (`Cache-Control: max-age=3600`).

## Development

- **Code Formatting**: `black .`
- **Linting**: `flake8 .`
- **Type Checking**: `mypy .`
- **Testing**: `pytest` (`tests/test_security.py` covers the security and caching behaviour)

## License

MIT License - see LICENSE file for details.
