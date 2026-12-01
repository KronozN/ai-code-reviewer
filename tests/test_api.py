"""
Integration tests for review and suggestion endpoints.

The LLM engine is mocked so tests never download or run a model.
"""

import pytest

FAKE_ANALYSIS = {
    "score": 88,
    "issues": ["Missing input validation"],
    "suggestions": ["Add try/except around the request"],
    "human_review_required": False,
    "priority": "low",
}

FAKE_SUGGESTIONS = [
    {
        "api_name": "TestAPI",
        "current_version": "v1",
        "recommended_version": "v2",
        "confidence_score": 0.9,
        "reasoning": "Newer stable version available",
        "documentation_url": "https://example.com/docs",
        "migration_guide": "https://example.com/migrate",
        "breaking_changes": [],
        "benefits": ["Bug fixes"],
    }
]


@pytest.fixture
def mock_ai_engine(monkeypatch):
    from app.core.ai_engine import ai_engine

    async def fake_analyze(code_content, language, project_context=""):
        return dict(FAKE_ANALYSIS)

    async def fake_suggest(code_content, language):
        return [dict(s) for s in FAKE_SUGGESTIONS]

    monkeypatch.setattr(ai_engine, "analyze_code", fake_analyze)
    monkeypatch.setattr(ai_engine, "suggest_api_versions", fake_suggest)


async def test_health(client):
    res = await client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "healthy"


async def test_root_redirects_to_frontend(client):
    res = await client.get("/", follow_redirects=False)
    assert res.status_code in (307, 308)
    assert "localhost:3000" in res.headers["location"]


async def test_submit_review(client, auth_headers, mock_ai_engine):
    res = await client.post(
        "/api/v1/review",
        json={
            "project_name": "test-project",
            "language": "python",
            "code_content": "import requests\nrequests.get('https://api.example.com')\n",
            "file_path": "src/client.py",
        },
        headers=auth_headers,
    )
    assert res.status_code == 200
    body = res.json()
    assert body["review_id"] > 0
    assert body["status"] == "completed"
    assert body["feedback"]["feedback"]["overall_score"] == 88
    assert body["suggestions"][0]["api_name"] == "TestAPI"


async def test_get_review_by_id(client, auth_headers, mock_ai_engine):
    create = await client.post(
        "/api/v1/review",
        json={
            "project_name": "p",
            "language": "python",
            "code_content": "x = 1",
        },
        headers=auth_headers,
    )
    review_id = create.json()["review_id"]

    res = await client.get(f"/api/v1/reviews/{review_id}", headers=auth_headers)
    assert res.status_code == 200
    assert res.json()["id"] == review_id


async def test_get_review_not_found(client, auth_headers):
    res = await client.get("/api/v1/reviews/99999", headers=auth_headers)
    assert res.status_code == 404


async def test_list_reviews_scoped_to_user(client, auth_headers, mock_ai_engine):
    await client.post(
        "/api/v1/review",
        json={"project_name": "p1", "language": "python", "code_content": "x=1"},
        headers=auth_headers,
    )
    res = await client.get("/api/v1/reviews", headers=auth_headers)
    assert res.status_code == 200
    reviews = res.json()
    assert len(reviews) >= 1
    assert all(r["review_status"] == "completed" for r in reviews)


async def test_suggest_endpoint(client, mock_ai_engine):
    res = await client.post(
        "/api/v1/suggest",
        json={"code_content": "requests.get('https://api.example.com')", "language": "python"},
    )
    assert res.status_code == 200
    assert res.json()["suggestions"][0]["api_name"] == "TestAPI"


async def test_versions_endpoint(client):
    res = await client.get("/api/v1/versions")
    assert res.status_code == 200
    assert len(res.json()["versions"]) > 0
