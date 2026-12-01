"""
API v1 router
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.ai_engine import ai_engine
from app.core.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.core.database import get_db
from app.core.feedback_generator import feedback_generator
from app.core.logging import get_logger
from app.core.preprocessor import code_preprocessor
from app.models.api_suggestion import APISuggestion
from app.models.code_review import CodeReview, CodeReviewCreate, CodeReviewResponse
from app.models.user import User, UserCreate, UserResponse

logger = get_logger(__name__)

router = APIRouter()


class SuggestRequest(BaseModel):
    """Request body for API suggestions"""
    code_content: str = Field(..., description="Code content to analyze")
    language: Optional[str] = Field(None, description="Programming language")
    file_path: Optional[str] = Field(None, description="Path to the file")


class ReviewResult(BaseModel):
    """Full result of a code review submission"""
    review_id: int
    status: str
    feedback: Dict[str, Any]
    suggestions: List[Dict[str, Any]]
    created_at: datetime


KNOWN_API_VERSIONS = [
    {
        "api_name": "Salesforce REST API",
        "current_version": "v57.0",
        "latest_version": "v58.0",
        "is_deprecated": False,
        "security_updates": True,
        "performance_improvements": True,
        "new_features": ["Bulk API 2.0 improvements", "Enhanced reporting"],
        "breaking_changes": [],
    },
    {
        "api_name": "GitHub REST API",
        "current_version": "2022-11-28",
        "latest_version": "2022-11-28",
        "is_deprecated": False,
        "security_updates": True,
        "performance_improvements": False,
        "new_features": [],
        "breaking_changes": [],
    },
    {
        "api_name": "AWS SDK",
        "current_version": "v2",
        "latest_version": "v3",
        "is_deprecated": True,
        "security_updates": True,
        "performance_improvements": True,
        "new_features": ["Modular architecture", "Smithy-based clients"],
        "breaking_changes": ["Client instantiation changes", "Response structure changes"],
    },
]


class TokenResponse(BaseModel):
    """JWT token response"""
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


@router.post("/auth/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: UserCreate, db: AsyncSession = Depends(get_db)):
    """Register a new user and return an access token"""
    existing = await db.execute(
        select(User).where((User.email == payload.email) | (User.username == payload.username))
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email or username already registered")

    import json as _json
    user = User(
        email=payload.email,
        username=payload.username,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role=payload.role or "developer",
        organization=payload.organization,
        skills=_json.dumps(payload.skills) if payload.skills else None,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    token = create_access_token({"sub": str(user.id)})
    return TokenResponse(access_token=token, user=user)


@router.post("/auth/login", response_model=TokenResponse)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    """Log in with username (or email) and password"""
    result = await db.execute(
        select(User).where((User.email == form_data.username) | (User.username == form_data.username))
    )
    user = result.scalar_one_or_none()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email/username or password",
        )
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled")

    token = create_access_token({"sub": str(user.id)})
    return TokenResponse(access_token=token, user=user)


@router.post("/review", response_model=ReviewResult)
async def submit_review(
    payload: CodeReviewCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Submit code for AI-powered review"""
    preprocessed = code_preprocessor.preprocess_code(
        payload.code_content, payload.file_path, payload.language
    )
    language = preprocessed.get("language") or payload.language

    ai_analysis = await ai_engine.analyze_code(
        preprocessed.get("cleaned_code", payload.code_content),
        language,
        payload.project_name,
    )
    feedback = feedback_generator.generate_feedback(ai_analysis, preprocessed)

    try:
        api_suggestions = await ai_engine.suggest_api_versions(
            preprocessed.get("cleaned_code", payload.code_content), language
        )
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
    )


@router.get("/reviews/{review_id}", response_model=CodeReviewResponse)
async def get_review(
    review_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a code review by ID"""
    result = await db.execute(select(CodeReview).where(CodeReview.id == review_id))
    review = result.scalar_one_or_none()
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")
    return review


@router.get("/reviews", response_model=List[CodeReviewResponse])
async def list_reviews(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List the current user's code reviews"""
    result = await db.execute(
        select(CodeReview)
        .where(CodeReview.user_id == current_user.id)
        .order_by(CodeReview.created_at.desc())
    )
    return result.scalars().all()


@router.post("/suggest")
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
async def get_api_versions():
    """Get known API version information"""
    return {"versions": KNOWN_API_VERSIONS}


api_router = router
