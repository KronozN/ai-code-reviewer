"""
API suggestion data models
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import Column, Integer, String, Text, DateTime, JSON, Boolean, ForeignKey, Float
from sqlalchemy.orm import relationship
from app.core.database import Base


class APISuggestion(Base):
    """Database model for API suggestions"""
    __tablename__ = "api_suggestions"
    
    id = Column(Integer, primary_key=True, index=True)
    code_review_id = Column(Integer, ForeignKey("code_reviews.id"), nullable=False, index=True)
    api_name = Column(String(255), nullable=False)
    current_version = Column(String(50), nullable=True)
    recommended_version = Column(String(50), nullable=False)
    confidence_score = Column(Float, default=0.0)  # 0.0-1.0
    reasoning = Column(Text, nullable=True)
    documentation_url = Column(String(500), nullable=True)
    migration_guide = Column(Text, nullable=True)
    breaking_changes = Column(JSON, nullable=True)
    benefits = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    code_review = relationship("CodeReview", back_populates="suggestions")


class APISuggestionCreate(BaseModel):
    """Pydantic model for creating API suggestions"""
    api_name: str = Field(..., description="Name of the API being suggested")
    recommended_version: str = Field(..., description="Recommended API version")
    current_version: Optional[str] = Field(None, description="Current API version if known")
    confidence_score: float = Field(0.0, ge=0.0, le=1.0, description="Confidence in recommendation (0.0-1.0)")
    reasoning: Optional[str] = Field(None, description="Reasoning behind the recommendation")
    documentation_url: Optional[str] = Field(None, description="URL to API documentation")
    migration_guide: Optional[str] = Field(None, description="Migration guide for the API")
    breaking_changes: Optional[List[str]] = Field(None, description="List of breaking changes")
    benefits: Optional[List[str]] = Field(None, description="List of benefits of upgrading")
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "api_name": "Salesforce REST API",
                "recommended_version": "v58.0",
                "current_version": "v57.0",
                "confidence_score": 0.95,
                "reasoning": "Latest version includes improved performance and new features",
                "documentation_url": "https://developer.salesforce.com/docs/atlas.en-us.api_rest.meta/api_rest/",
                "migration_guide": "https://developer.salesforce.com/docs/atlas.en-us.api_rest.meta/api_rest/migration_guide.html",
                "breaking_changes": ["Deprecated field 'old_field'", "New required parameter 'auth_token'"],
                "benefits": ["20% performance improvement", "New bulk operations", "Enhanced security"]
            }
        },
    )


class APISuggestionResponse(BaseModel):
    """Pydantic model for API suggestion responses"""
    id: int
    api_name: str
    current_version: Optional[str]
    recommended_version: str
    confidence_score: float
    reasoning: Optional[str]
    documentation_url: Optional[str]
    migration_guide: Optional[str]
    breaking_changes: Optional[List[str]]
    benefits: Optional[List[str]]
    created_at: datetime
    
    model_config = ConfigDict(
        from_attributes=True,
    )


class APIVersionInfo(BaseModel):
    """Pydantic model for API version information"""
    api_name: str
    current_version: str
    latest_version: str
    is_deprecated: bool
    end_of_life_date: Optional[datetime]
    security_updates: bool
    performance_improvements: bool
    new_features: List[str]
    breaking_changes: List[str]
    
    model_config = ConfigDict(
        from_attributes=True,
    )


class APISuggestionSummary(BaseModel):
    """Pydantic model for API suggestion summaries"""
    total_suggestions: int
    high_confidence_suggestions: int
    apis_with_updates: int
    average_confidence: float
    top_apis: List[Dict[str, Any]]
    
    model_config = ConfigDict(
        from_attributes=True,
    )
