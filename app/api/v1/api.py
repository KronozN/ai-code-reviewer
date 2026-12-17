"""
API v1 router
"""

import json
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import StreamingResponse
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import analytics, cache
from app.core.analytics import ReviewFilters, review_filters
from app.core.ai_engine import ai_engine
from app.core.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    token_claims,
    verify_and_update_password,
)
from app.core.config import settings
from app.core.database import get_db
from app.core.feedback_generator import feedback_generator
from app.core.logging import get_logger
from app.core.preprocessor import code_preprocessor
from app.core.rate_limit import enforce, limit_by_ip
from app.models.api_suggestion import APISuggestion
from app.models.code_review import (
    CodeReview,
    CodeReviewCreate,
    CodeReviewDetail,
    CodeReviewResponse,
    SimilarReview,
    _normalize_language,
    _reject_control_chars,
)
from app.models.user import User, UserCreate, UserResponse

logger = get_logger(__name__)

router = APIRouter()

# Bump when the prompt or analysis schema changes, so stale cached analyses are ignored
ANALYSIS_CACHE_VERSION = "v2"


class SuggestRequest(BaseModel):
    """Request body for API suggestions"""
    code_content: str = Field(..., min_length=1, max_length=settings.MAX_CODE_CHARS,
                              description="Code content to analyze")
    language: Optional[str] = Field(None, description="Programming language")
    file_path: Optional[str] = Field(None, max_length=500, description="Path to the file")

    model_config = ConfigDict(extra="forbid")

    @field_validator("language", mode="before")
    @classmethod
    def check_language(cls, v):
        return _normalize_language(v)

    @field_validator("file_path")
    @classmethod
    def check_path(cls, v):
        return _reject_control_chars(v)


class ReviewResult(BaseModel):
    """Full result of a code review submission"""
    review_id: int
    status: str
    feedback: Dict[str, Any]
    suggestions: List[Dict[str, Any]]
    created_at: datetime
    cached: bool = False


# Reference data for /versions. Sources checked December 2026:
#   Salesforce: Winter '27 release notes (API v68.0); versions 21.0-30.0 retired June 2025
#   GitHub:     docs.github.com/en/rest/about-the-rest-api/api-versions
#   AWS SDK JS: aws.amazon.com/blogs/developer/announcing-end-of-support-for-aws-sdk-for-javascript-v2
API_VERSIONS_LAST_VERIFIED = "2026-12"
KNOWN_API_VERSIONS = [
    {
        "api_name": "Salesforce REST API",
        "current_version": "v67.0",
        "latest_version": "v68.0",
        "minimum_supported_version": "v31.0",
        "is_deprecated": False,
        "security_updates": True,
        "performance_improvements": True,
        "new_features": ["Winter '27 release (API v68.0)"],
        "breaking_changes": [
            "From v67.0, Apex database operations run in user mode by default",
            "API versions 21.0-30.0 are retired",
        ],
        "documentation_url": "https://developer.salesforce.com/docs/atlas.en-us.api_rest.meta/api_rest/",
    },
    {
        "api_name": "GitHub REST API",
        "current_version": "2022-11-28",
        "latest_version": "2026-03-10",
        "minimum_supported_version": "2022-11-28",
        "is_deprecated": False,
        "security_updates": True,
        "performance_improvements": False,
        "new_features": ["API version 2026-03-10"],
        "breaking_changes": [
            "Requests without an X-GitHub-Api-Version header use 2022-11-28; "
            "send the header to opt in to newer versions",
            "A version stays supported for 24 months after a newer one is released; retired versions return 410 Gone",
        ],
        "documentation_url": "https://docs.github.com/en/rest/about-the-rest-api/api-versions",
    },
    {
        "api_name": "AWS SDK for JavaScript",
        "current_version": "v2",
        "latest_version": "v3",
        "minimum_supported_version": "v3",
        "is_deprecated": True,
        "end_of_support": "2025-09-08",
        "security_updates": False,
        "performance_improvements": True,
        "new_features": ["Modular packages", "First-class TypeScript", "Middleware stack"],
        "breaking_changes": [
            "v2 reached end-of-support on 2025-09-08 and receives no further updates, including security fixes",
            "Client instantiation and response structures differ in v3",
        ],
        "documentation_url": "https://docs.aws.amazon.com/sdk-for-javascript/v3/developer-guide/migrating.html",
    },
]


class TokenResponse(BaseModel):
    """JWT token response"""
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


@router.post(
    "/auth/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_by_ip("auth", "RATE_LIMIT_AUTH_PER_MINUTE"))],
)
async def register(payload: UserCreate, db: AsyncSession = Depends(get_db)):
    """Register a new user and return an access token"""
    email = payload.email.strip().lower()  # emails are matched case-insensitively
    existing = await db.execute(
        select(User).where((func.lower(User.email) == email) | (User.username == payload.username))
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email or username already registered")

    user = User(
        email=email,
        username=payload.username,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role="developer",  # never taken from the request
        organization=payload.organization,
        skills=json.dumps(payload.skills) if payload.skills else None,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    token = create_access_token(token_claims(user))
    return TokenResponse(access_token=token, user=user)


@router.post(
    "/auth/login",
    response_model=TokenResponse,
    dependencies=[Depends(limit_by_ip("auth", "RATE_LIMIT_AUTH_PER_MINUTE"))],
)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    """Log in with username (or email) and password"""
    identifier = form_data.username.strip().lower()[:255]
    # Second limit per account, so guesses spread across many IPs still get throttled
    await enforce("login-account", identifier, settings.RATE_LIMIT_AUTH_PER_MINUTE)

    # Email: case-insensitive (bound parameter, no SQL built from input); username: exact
    result = await db.execute(
        select(User).where((func.lower(User.email) == identifier) | (User.username == form_data.username.strip()))
    )
    user = result.scalar_one_or_none()
    # Always run a hash check (dummy hash for unknown users) so timing doesn't reveal accounts
    valid, new_hash = verify_and_update_password(
        form_data.password[:128], user.hashed_password if user else None
    )
    if not user or not valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email/username or password",
        )
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled")

    if new_hash:  # transparent upgrade from legacy PBKDF2 / outdated Argon2 parameters
        user.hashed_password = new_hash
        await db.commit()
        await db.refresh(user)

    token = create_access_token(token_claims(user))
    return TokenResponse(access_token=token, user=user)


async def _cached_analysis(cleaned_code: str, language: str, project_name: str) -> tuple[Dict[str, Any], bool]:
    """Run the LLM analysis, reusing a cached result for identical code + language."""
    key = cache.make_key(
        "analysis", ANALYSIS_CACHE_VERSION, settings.LLM_MODEL_NAME, language, cleaned_code
    )
    hit = await cache.get_json(key)
    if isinstance(hit, dict):
        return hit, True

    analysis = await ai_engine.analyze_code(cleaned_code, language, project_name)
    # Only cache real model output; a fallback should be retried next time
    if analysis.get("source") != "fallback":
        await cache.set_json(key, analysis, settings.REVIEW_CACHE_TTL_SECONDS)
    return analysis, False


def _score_of(feedback: Dict[str, Any]) -> Optional[int]:
    try:
        return max(0, min(100, int(feedback["feedback"]["overall_score"])))
    except (KeyError, TypeError, ValueError):
        return None


@router.post("/auth/logout-all", status_code=status.HTTP_204_NO_CONTENT)
async def logout_all(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """
    SECURITY: revoke every access token issued to this user so far, on all devices,
    by bumping the token version that get_current_user checks.
    """
    current_user.token_version = (current_user.token_version or 0) + 1
    await db.commit()
    logger.info("All tokens revoked for user %s", current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/review", response_model=ReviewResult)
async def submit_review(
    payload: CodeReviewCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Submit code for AI-powered review"""
    # Per-user limit: each review can occupy the model for tens of seconds
    await enforce("review", str(current_user.id), settings.RATE_LIMIT_REVIEW_PER_MINUTE)

    preprocessed = code_preprocessor.preprocess_code(
        payload.code_content, payload.file_path, payload.language
    )
    language = preprocessed.get("language") or payload.language
    cleaned_code = preprocessed.get("cleaned_code", payload.code_content)

    ai_analysis, was_cached = await _cached_analysis(cleaned_code, language, payload.project_name)
    feedback = feedback_generator.generate_feedback(ai_analysis, preprocessed)

    try:
        api_suggestions = await ai_engine.suggest_api_versions(cleaned_code, language)
    except Exception as e:
        logger.error(f"API suggestion generation failed: {e}")
        api_suggestions = []

    review = CodeReview(
        user_id=current_user.id,
        project_name=payload.project_name,
        language=language,
        code_content=payload.code_content,
        file_path=payload.file_path,
        review_status="completed",
        ai_feedback=feedback,
        human_review_required=feedback.get("human_review_required", False),
        priority_score=feedback.get("priority_score", payload.priority_score or 0),
        overall_score=_score_of(feedback),
        source_url=payload.source_url,
    )
    db.add(review)
    await db.flush()

    for suggestion in api_suggestions:
        db.add(APISuggestion(code_review_id=review.id, **{
            k: v for k, v in suggestion.items()
            if k in {
                "api_name", "current_version", "recommended_version",
                "confidence_score", "reasoning", "documentation_url",
                "migration_guide", "breaking_changes", "benefits",
            }
        }))

    await db.commit()
    await db.refresh(review)

    return ReviewResult(
        review_id=review.id,
        status=review.review_status,
        feedback=feedback,
        suggestions=api_suggestions,
        created_at=review.created_at,
        cached=was_cached,
    )


@router.get("/reviews", response_model=List[CodeReviewResponse])
async def list_reviews(
    response: Response,
    limit: int = Query(20, ge=1, le=100, description="Page size (max 100)"),
    offset: int = Query(0, ge=0, le=100_000, description="Items to skip"),
    filters: ReviewFilters = Depends(review_filters),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List the current user's code reviews, newest first. Filterable; total in X-Total-Count."""
    total = await db.scalar(filters.apply(select(func.count(CodeReview.id)), current_user.id))
    response.headers["X-Total-Count"] = str(total or 0)
    result = await db.execute(
        filters.apply(select(CodeReview), current_user.id)
        .order_by(CodeReview.created_at.desc(), CodeReview.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return result.scalars().all()


# Cap for aggregate endpoints: keeps stats/export bounded for very large histories
MAX_ANALYTICS_ROWS = 10_000


@router.get("/reviews/stats")
async def review_stats(
    filters: ReviewFilters = Depends(review_filters),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Aggregates for the dashboard: scores, trends, issue categories, projects, recommendations"""
    result = await db.execute(
        filters.apply(select(*analytics.SUMMARY_COLUMNS), current_user.id)
        .order_by(CodeReview.created_at.desc())
        .limit(MAX_ANALYTICS_ROWS)
    )
    return analytics.build_stats(result.all(), filters)


@router.get("/reviews/export.csv")
async def export_reviews_csv(
    filters: ReviewFilters = Depends(review_filters),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Download the filtered reviews as CSV (formula-injection safe)"""
    result = await db.execute(
        filters.apply(select(*analytics.SUMMARY_COLUMNS), current_user.id)
        .order_by(CodeReview.created_at.desc())
        .limit(MAX_ANALYTICS_ROWS)
    )
    rows = result.all()
    filename = f"code-reviews-{datetime.now().strftime('%Y%m%d-%H%M')}.csv"
    return StreamingResponse(
        analytics.csv_rows(rows),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


async def _owned_review(db: AsyncSession, review_id: int, user_id: int) -> CodeReview:
    result = await db.execute(
        select(CodeReview).where(
            CodeReview.id == review_id,
            CodeReview.user_id == user_id,  # ownership: no reading other users' code
        )
    )
    review = result.scalar_one_or_none()
    if not review:
        # 404 (not 403) for others' reviews too, so IDs can't be probed
        raise HTTPException(status_code=404, detail="Review not found")
    return review


@router.get("/reviews/{review_id}", response_model=CodeReviewDetail)
async def get_review(
    review_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get one of the current user's reviews, including its code and API suggestions"""
    review = await _owned_review(db, review_id, current_user.id)
    rows = await db.execute(
        select(APISuggestion).where(APISuggestion.code_review_id == review.id).order_by(APISuggestion.id)
    )
    detail = CodeReviewDetail.model_validate(review)
    detail.api_suggestions = [
        {
            "api_name": s.api_name,
            "current_version": s.current_version,
            "recommended_version": s.recommended_version,
            "reasoning": s.reasoning,
            "documentation_url": s.documentation_url,
        }
        for s in rows.scalars().all()
    ]
    return detail


SIMILAR_CANDIDATES = 500  # newest reviews compared against


@router.get("/reviews/{review_id}/similar", response_model=List[SimilarReview])
async def similar_reviews(
    review_id: int,
    limit: int = Query(5, ge=1, le=20),
    min_similarity: float = Query(0.2, ge=0.0, le=1.0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Your other reviews whose code is most similar to this one (token-shingle Jaccard)"""
    target = await _owned_review(db, review_id, current_user.id)
    target_shingles = analytics.shingles(target.code_content)
    result = await db.execute(
        select(CodeReview)
        .where(CodeReview.user_id == current_user.id, CodeReview.id != review_id)
        .order_by(CodeReview.created_at.desc())
        .limit(SIMILAR_CANDIDATES)
    )
    scored = []
    for other in result.scalars().all():
        sim = analytics.jaccard(target_shingles, analytics.shingles(other.code_content))
        if sim >= min_similarity:
            scored.append((sim, other))
    scored.sort(key=lambda x: (-x[0], -x[1].id))
    return [
        SimilarReview(
            id=o.id, project_name=o.project_name, language=o.language, file_path=o.file_path,
            overall_score=o.overall_score, created_at=o.created_at, similarity=round(sim, 3),
        )
        for sim, o in scored[:limit]
    ]


@router.post(
    "/suggest",
    dependencies=[Depends(limit_by_ip("suggest", "RATE_LIMIT_SUGGEST_PER_MINUTE"))],
)
async def suggest_api_versions(payload: SuggestRequest):
    """Get API version suggestions for code without creating a review"""
    preprocessed = code_preprocessor.preprocess_code(
        payload.code_content, payload.file_path, payload.language
    )
    language = preprocessed.get("language") or payload.language or "unknown"

    suggestions = await ai_engine.suggest_api_versions(
        preprocessed.get("cleaned_code", payload.code_content), language
    )
    return {"suggestions": suggestions}


@router.get("/versions")
async def get_api_versions(response: Response):
    """Get known API version information"""
    # Static reference data: let browsers and proxies cache it for an hour
    response.headers["Cache-Control"] = "public, max-age=3600"
    return {"versions": KNOWN_API_VERSIONS, "last_verified": API_VERSIONS_LAST_VERIFIED}


api_router = router
