"""
Dashboard endpoints: filters, stats, CSV export, review detail, similar code.
The LLM engine is mocked; each review's score is taken from a "# score=N" marker.
"""

import csv
import io
import re
import uuid
from datetime import timedelta

import pytest


@pytest.fixture(autouse=True)
def scored_engine(monkeypatch):
    from app.core.ai_engine import ai_engine

    async def fake_analyze(code_content, language, project_context=""):
        m = re.search(r"SCORE = (\d+)", code_content)
        return {
            "score": int(m.group(1)) if m else 50,
            "issues": ["Security: hard-coded API key", "Performance: request inside a loop"],
            "suggestions": ["Load secrets from the environment"],
            "human_review_required": False,
            "priority": "medium",
            "source": "model",
        }

    async def fake_suggest(code_content, language):
        return [{"api_name": "api.github.com", "current_version": "unknown", "recommended_version": "latest",
                 "confidence_score": 0.5, "reasoning": "detected", "documentation_url": None,
                 "migration_guide": None, "breaking_changes": [], "benefits": []}]

    monkeypatch.setattr(ai_engine, "analyze_code", fake_analyze)
    monkeypatch.setattr(ai_engine, "suggest_api_versions", fake_suggest)


async def _user(client):
    u = f"d_{uuid.uuid4().hex[:8]}"
    res = await client.post("/api/v1/auth/register", json={
        "email": f"{u}@example.com", "username": u, "password": "password123"})
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


async def _submit(client, headers, project, code, language="python", **extra):
    body = {"project_name": project, "language": language, "code_content": code, **extra}
    res = await client.post("/api/v1/review", json=body, headers=headers)
    assert res.status_code == 200, res.text
    return res.json()["review_id"]


CODE_A = """
import requests
API_KEY = "sk-live-123"
def fetch_users(page):
    resp = requests.get("https://api.github.com/users", params={"page": page})
    return resp.json()
"""


@pytest.fixture
async def seeded(client):
    h = await _user(client)
    ids = {
        "a1": await _submit(client, h, "billing-api", CODE_A + "SCORE = 90", file_path="src/users.py",
                            source_url="https://github.com/acme/billing/blob/main/src/users.py"),
        "a2": await _submit(client, h, "billing-api", CODE_A.replace("page", "pg") + "SCORE = 70"),
        "b1": await _submit(client, h, "web-frontend", "const x = await fetch('/a'); SCORE = 40",
                            language="javascript"),
    }
    return h, ids


# --- list + filters -------------------------------------------------------------

async def test_list_filters_and_total_header(client, seeded):
    h, ids = seeded
    res = await client.get("/api/v1/reviews", params={"project": "billing-api"}, headers=h)
    assert res.headers["x-total-count"] == "2"
    assert {r["id"] for r in res.json()} == {ids["a1"], ids["a2"]}

    by_lang = await client.get("/api/v1/reviews", params={"language": "JavaScript"}, headers=h)
    assert [r["id"] for r in by_lang.json()] == [ids["b1"]]

    by_score = await client.get("/api/v1/reviews", params={"min_score": 60, "max_score": 80}, headers=h)
    assert [r["id"] for r in by_score.json()] == [ids["a2"]]

    search = await client.get("/api/v1/reviews", params={"q": "users.py"}, headers=h)
    assert [r["id"] for r in search.json()] == [ids["a1"]]


async def test_search_treats_wildcards_literally(client, seeded):
    h, _ = seeded
    res = await client.get("/api/v1/reviews", params={"q": "%"}, headers=h)
    assert res.headers["x-total-count"] == "0"


@pytest.mark.parametrize("tz", ["UTC", "Australia/Sydney", "America/Los_Angeles", "Pacific/Kiritimati"])
async def test_date_range_uses_the_users_local_day(client, seeded, tz):
    """'Today' must mean the user's today, even when UTC is on a different date."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    h, _ = seeded
    today = datetime.now(ZoneInfo(tz)).date()
    params = {"date_from": today.isoformat(), "date_to": today.isoformat(), "tz": tz}
    res = await client.get("/api/v1/reviews", params=params, headers=h)
    assert res.headers["x-total-count"] == "3"
    params = {"date_from": (today + timedelta(days=1)).isoformat(), "tz": tz}
    assert (await client.get("/api/v1/reviews", params=params, headers=h)).headers["x-total-count"] == "0"
    stats = (await client.get("/api/v1/reviews/stats", params={"tz": tz}, headers=h)).json()
    assert stats["score_trend"][-1]["date"] == today.isoformat()


async def test_unknown_timezone_rejected(client, seeded):
    h, _ = seeded
    res = await client.get("/api/v1/reviews", params={"tz": "../../etc/passwd"}, headers=h)
    assert res.status_code == 422


@pytest.mark.parametrize("params", [
    {"min_score": 80, "max_score": 20},
    {"date_from": "2026-12-10", "date_to": "2026-12-01"},
    {"language": "cobol"},
    {"min_score": 101},
    {"q": "x" * 101},
])
async def test_invalid_filters_rejected(client, seeded, params):
    h, _ = seeded
    res = await client.get("/api/v1/reviews/stats", params=params, headers=h)
    assert res.status_code == 422


# --- stats -------------------------------------------------------------------------

async def test_stats_aggregates(client, seeded):
    h, _ = seeded
    s = (await client.get("/api/v1/reviews/stats", headers=h)).json()
    assert s["total_reviews"] == 3
    assert s["average_score"] == pytest.approx((90 + 70 + 40) / 3, abs=0.1)
    assert s["project_count"] == 2
    assert s["by_language"] == {"python": 2, "javascript": 1}
    assert s["issues_by_category"]["security"] == 3
    assert s["issues_by_category"]["performance"] == 3
    assert s["score_distribution"] == {"0-39": 0, "40-59": 1, "60-79": 1, "80-100": 1}
    billing = next(p for p in s["projects"] if p["project_name"] == "billing-api")
    assert billing["review_count"] == 2 and billing["average_score"] == 80.0
    assert s["score_trend"][0]["count"] == 3
    assert s["top_recommendations"]


async def test_stats_respect_filters(client, seeded):
    h, _ = seeded
    s = (await client.get("/api/v1/reviews/stats", params={"project": "web-frontend"}, headers=h)).json()
    assert s["total_reviews"] == 1 and s["average_score"] == 40.0


async def test_stats_only_count_own_reviews(client, seeded):
    other = await _user(client)
    s = (await client.get("/api/v1/reviews/stats", headers=other)).json()
    assert s["total_reviews"] == 0 and s["average_score"] is None


# --- CSV ---------------------------------------------------------------------------

async def test_csv_export(client, seeded):
    h, ids = seeded
    res = await client.get("/api/v1/reviews/export.csv", params={"project": "billing-api"}, headers=h)
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/csv")
    assert "attachment" in res.headers["content-disposition"]
    rows = list(csv.DictReader(io.StringIO(res.text.lstrip("﻿"))))
    assert {int(r["review_id"]) for r in rows} == {ids["a1"], ids["a2"]}
    a1 = next(r for r in rows if int(r["review_id"]) == ids["a1"])
    assert a1["score"] == "90" and a1["security_issues"] == "1"
    assert a1["source_url"].startswith("https://github.com/")


async def test_csv_neutralises_formula_injection(client):
    h = await _user(client)
    await _submit(client, h, '=HYPERLINK("http://evil.example","click")', "x = 1")
    res = await client.get("/api/v1/reviews/export.csv", headers=h)
    row = next(csv.DictReader(io.StringIO(res.text.lstrip("﻿"))))
    assert row["project"].startswith("'=")


async def test_csv_requires_auth(client):
    assert (await client.get("/api/v1/reviews/export.csv")).status_code == 401


# --- detail ------------------------------------------------------------------------

async def test_detail_includes_code_links_and_suggestions(client, seeded):
    h, ids = seeded
    d = (await client.get(f"/api/v1/reviews/{ids['a1']}", headers=h)).json()
    assert "API_KEY" in d["code_content"]
    assert d["overall_score"] == 90
    assert d["source_url"] == "https://github.com/acme/billing/blob/main/src/users.py"
    assert d["api_suggestions"][0]["api_name"] == "api.github.com"


@pytest.mark.parametrize("url", [
    "javascript:alert(1)", "data:text/html,<script>", "ftp://example.com/x",
    "https:///nohost", "https://user:pass@example.com/", "not a url",
])
async def test_source_url_must_be_safe_http(client, url):
    h = await _user(client)
    res = await client.post("/api/v1/review", json={
        "project_name": "p", "language": "python", "code_content": "x=1", "source_url": url}, headers=h)
    assert res.status_code == 422


# --- similar -----------------------------------------------------------------------

async def test_similar_ranks_near_duplicates_first(client, seeded):
    h, ids = seeded
    sims = (await client.get(f"/api/v1/reviews/{ids['a1']}/similar", headers=h)).json()
    assert sims[0]["id"] == ids["a2"]
    assert 0.2 <= sims[0]["similarity"] <= 1
    assert ids["b1"] not in {s["id"] for s in sims}  # unrelated code filtered out
    assert ids["a1"] not in {s["id"] for s in sims}  # never itself


async def test_similar_never_returns_other_users_code(client, seeded):
    h, ids = seeded
    other = await _user(client)
    await _submit(client, other, "copycat", CODE_A)
    sims = (await client.get(f"/api/v1/reviews/{ids['a1']}/similar", headers=h)).json()
    assert all(s["project_name"] != "copycat" for s in sims)
    assert (await client.get(f"/api/v1/reviews/{ids['a1']}/similar", headers=other)).status_code == 404


def test_similarity_ignores_comments_and_whitespace():
    from app.core.analytics import jaccard, shingles

    a = shingles("def f(x):\n    return x + 1  # add one")
    b = shingles("def f(x):   return x + 1")
    assert jaccard(a, b) == 1.0
