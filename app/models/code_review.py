"""
Code review data models
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import Column, Integer, String, Text, DateTime, JSON, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from app.core.database import Base


class CodeReview(Base):
    """Database model for code reviews"""
    __tablename__ = "code_reviews"
    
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
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="code_reviews")
    suggestions = relationship("APISuggestion", back_populates="code_review")


class CodeReviewCreate(BaseModel):
    """Pydantic model for creating code reviews"""
    project_name: str = Field(..., description="Name of the project being reviewed")
    language: str = Field(..., description="Programming language of the code")
    code_content: str = Field(..., description="The code content to review")
    file_path: Optional[str] = Field(None, description="Path to the file being reviewed")
    priority_score: Optional[int] = Field(0, ge=0, le=100, description="Priority score (0-100)")
    
    model_config = ConfigDict(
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
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(
        from_attributes=True,
    )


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
