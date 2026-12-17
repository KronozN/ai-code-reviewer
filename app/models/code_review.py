"""
Code review data models
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from urllib.parse import urlparse
from pydantic import BaseModel, Field, ConfigDict, field_validator
from sqlalchemy import Column, Integer, String, Text, DateTime, JSON, Boolean, ForeignKey, Index
from sqlalchemy.orm import relationship
from app.core.config import SUPPORTED_LANGUAGES, settings
from app.core.database import Base


class CodeReview(Base):
    """Database model for code reviews"""
    __tablename__ = "code_reviews"
    # Serves "list my reviews, newest first" without a table scan
    __table_args__ = (Index("ix_code_reviews_user_created", "user_id", "created_at"),)
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    project_name = Column(String(255), nullable=False)
    language = Column(String(50), nullable=False)  # nodejs, lambda, docker, etc.
    code_content = Column(Text, nullable=False)
    file_path = Column(String(500), nullable=True)
    review_status = Column(String(50), default="pending")  # pending, in_progress, completed, failed
    ai_feedback = Column(JSON, nullable=True)
    human_review_required = Column(Boolean, default=False)
    priority_score = Column(Integer, default=0)  # 0-100, higher = more critical
    # Denormalised from ai_feedback so it can be filtered, sorted and charted in SQL
    overall_score = Column(Integer, nullable=True, index=True)
    source_url = Column(String(500), nullable=True)  # link to the code (repo / file)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="code_reviews")
    suggestions = relationship("APISuggestion", back_populates="code_review")


def _reject_control_chars(v: Optional[str], allow_newlines: bool = False) -> Optional[str]:
    if v is None:
        return v
    allowed = {"\n", "\r", "\t"} if allow_newlines else set()
    if any((ord(c) < 32 or ord(c) == 127) and c not in allowed for c in v):
        raise ValueError("must not contain control characters")
    return v


def validate_external_url(v: Optional[str]) -> Optional[str]:
    """Accept only absolute http(s) URLs with a host: blocks javascript:/data: links (XSS via href)."""
    if v is None:
        return v
    v = v.strip()
    if not v:
        return None
    _reject_control_chars(v)
    parsed = urlparse(v)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("must be an http(s) URL with a host and no credentials")
    return v


def _normalize_language(v: Any) -> Any:
    if isinstance(v, str):
        v = v.strip().lower()
        if v not in SUPPORTED_LANGUAGES:
            raise ValueError(f"unsupported language; use one of: {', '.join(SUPPORTED_LANGUAGES)}")
    return v


class CodeReviewCreate(BaseModel):
    """Pydantic model for creating code reviews"""
    project_name: str = Field(..., min_length=1, max_length=255, description="Name of the project being reviewed")
    language: str = Field(..., description="Programming language of the code")
    code_content: str = Field(
        ..., min_length=1, max_length=settings.MAX_CODE_CHARS, description="The code content to review"
    )
    file_path: Optional[str] = Field(None, max_length=500, description="Path to the file being reviewed")
    priority_score: Optional[int] = Field(0, ge=0, le=100, description="Priority score (0-100)")
    source_url: Optional[str] = Field(
        None, max_length=500, description="Link to the code, e.g. the file on GitHub (http/https only)"
    )

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "project_name": "CRM API Connector",
                "language": "nodejs",
                "code_content": "const axios = require('axios');\n\nasync function fetchData() {\n  // API call implementation\n}",
                "file_path": "src/connector.js",
                "priority_score": 75
            }
        },
    )

    @field_validator("language", mode="before")
    @classmethod
    def check_language(cls, v):
        return _normalize_language(v)

    @field_validator("project_name", "file_path")
    @classmethod
    def check_single_line(cls, v):
        v = _reject_control_chars(v)
        if v is not None and not v.strip():
            raise ValueError("must not be blank")
        return v.strip() if v is not None else v

    @field_validator("source_url")
    @classmethod
    def check_source_url(cls, v):
        return validate_external_url(v)

    @field_validator("code_content")
    @classmethod
    def check_code(cls, v):
        if not v.strip():
            raise ValueError("must not be blank")
        if "\x00" in v:
            raise ValueError("must not contain NUL bytes")
        return v


class CodeReviewUpdate(BaseModel):
    """Pydantic model for updating code reviews"""
    review_status: Optional[str] = Field(None, description="New review status")
    ai_feedback: Optional[Dict[str, Any]] = Field(None, description="AI-generated feedback")
    human_review_required: Optional[bool] = Field(None, description="Whether human review is needed")
    priority_score: Optional[int] = Field(None, ge=0, le=100, description="Updated priority score")
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "review_status": "completed",
                "ai_feedback": {
                    "score": 85,
                    "issues": ["Missing error handling", "API version outdated"],
                    "suggestions": ["Add try-catch blocks", "Update to v2.1 API"]
                },
                "human_review_required": False,
                "priority_score": 60
            }
        },
    )


class CodeReviewResponse(BaseModel):
    """Pydantic model for code review responses"""
    id: int
    project_name: str
    language: str
    review_status: str
    ai_feedback: Optional[Dict[str, Any]]
    human_review_required: bool
    priority_score: int
    overall_score: Optional[int] = None
    file_path: Optional[str] = None
    source_url: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
    )


class CodeReviewDetail(CodeReviewResponse):
    """One review with its code and API suggestions (owner only)"""
    code_content: str
    api_suggestions: List[Dict[str, Any]] = []


class SimilarReview(BaseModel):
    """A review whose code resembles another one"""
    id: int
    project_name: str
    language: str
    file_path: Optional[str] = None
    overall_score: Optional[int] = None
    created_at: datetime
    similarity: float = Field(..., ge=0, le=1, description="Jaccard similarity of code token shingles")


class CodeReviewSummary(BaseModel):
    """Pydantic model for code review summaries"""
    total_reviews: int
    completed_reviews: int
    pending_reviews: int
    human_review_required: int
    average_score: float
    language_distribution: Dict[str, int]
    
    model_config = ConfigDict(
        from_attributes=True,
    )
