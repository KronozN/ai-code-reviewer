"""
User data models
"""

import json
from datetime import datetime
from typing import Annotated, Optional, List
from pydantic import BaseModel, Field, EmailStr, field_validator, ConfigDict
from sqlalchemy import Column, Integer, String, DateTime, Boolean, Text
from sqlalchemy.orm import relationship
from app.core.database import Base


class User(Base):
    """Database model for users"""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    username = Column(String(100), unique=True, index=True, nullable=False)
    full_name = Column(String(255), nullable=True)
    hashed_password = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True)
    is_superuser = Column(Boolean, default=False)
    # SECURITY: copied into every JWT as "ver". Bumping it revokes all tokens
    # issued earlier (logout everywhere). Nullable so the additive migration can add it.
    token_version = Column(Integer, nullable=True, default=0)
    role = Column(String(50), default="developer")  # developer, reviewer, admin
    organization = Column(String(255), nullable=True)
    skills = Column(Text, nullable=True)  # JSON string of skills
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    code_reviews = relationship("CodeReview", back_populates="user")


class UserCreate(BaseModel):
    """Self-registration payload. Role is not accepted: new users are always developers."""
    email: EmailStr = Field(..., max_length=255, description="User's email address")
    username: str = Field(
        ..., min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_.-]+$",
        description="Unique username (letters, digits, _ . -)",
    )
    full_name: Optional[str] = Field(None, max_length=255, description="User's full name")
    # Upper bound keeps hashing cost bounded (long-password DoS)
    password: str = Field(..., min_length=8, max_length=128, description="User's password")
    organization: Optional[str] = Field(None, max_length=255, description="User's organization")
    skills: Optional[List[Annotated[str, Field(min_length=1, max_length=50)]]] = Field(
        None, max_length=50, description="List of user's technical skills"
    )

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        json_schema_extra={
            "example": {
                "email": "developer@example.com",
                "username": "johndoe",
                "full_name": "John Doe",
                "password": "securepassword123",
                "organization": "Tech Corp",
                "skills": ["Node.js", "AWS Lambda", "Docker", "REST APIs"]
            }
        },
    )

    @field_validator("username", "full_name", "organization")
    @classmethod
    def no_control_chars(cls, v):
        if v is not None and any(ord(c) < 32 or ord(c) == 127 for c in v):
            raise ValueError("must not contain control characters")
        return v


class UserUpdate(BaseModel):
    """Pydantic model for updating users"""
    full_name: Optional[str] = Field(None, description="Updated full name")
    role: Optional[str] = Field(None, description="Updated role")
    organization: Optional[str] = Field(None, description="Updated organization")
    skills: Optional[List[str]] = Field(None, description="Updated skills list")
    is_active: Optional[bool] = Field(None, description="Account activation status")
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "full_name": "John Smith",
                "role": "senior_developer",
                "organization": "Advanced Tech Corp",
                "skills": ["Node.js", "AWS Lambda", "Docker", "REST APIs", "GraphQL"],
                "is_active": True
            }
        },
    )


class UserResponse(BaseModel):
    """Pydantic model for user responses"""
    id: int
    email: str
    username: str
    full_name: Optional[str]
    is_active: bool
    role: str
    organization: Optional[str]
    skills: Optional[List[str]]
    created_at: datetime
    updated_at: datetime

    @field_validator("skills", mode="before")
    @classmethod
    def parse_skills(cls, v):
        if isinstance(v, str):
            try:
                return json.loads(v)
            except (ValueError, TypeError):
                return None
        return v

    model_config = ConfigDict(
        from_attributes=True,
    )


class UserLogin(BaseModel):
    """Pydantic model for user login"""
    email: EmailStr = Field(..., description="User's email address")
    password: str = Field(..., description="User's password")
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "email": "developer@example.com",
                "password": "securepassword123"
            }
        },
    )


class UserProfile(BaseModel):
    """Pydantic model for user profile information"""
    id: int
    email: str
    username: str
    full_name: Optional[str]
    role: str
    organization: Optional[str]
    skills: Optional[List[str]]
    total_reviews: int
    completed_reviews: int
    average_score: float
    created_at: datetime
    
    model_config = ConfigDict(
        from_attributes=True,
    )
