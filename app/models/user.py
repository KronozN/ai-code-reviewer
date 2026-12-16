"""
User data models
"""

import json
from datetime import datetime
from typing import Optional, List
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
    role = Column(String(50), default="developer")  # developer, reviewer, admin
    organization = Column(String(255), nullable=True)
    skills = Column(Text, nullable=True)  # JSON string of skills
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    code_reviews = relationship("CodeReview", back_populates="user")


class UserCreate(BaseModel):
    """Pydantic model for creating users"""
    email: EmailStr = Field(..., description="User's email address")
    username: str = Field(..., min_length=3, max_length=100, description="Unique username")
    full_name: Optional[str] = Field(None, description="User's full name")
    password: str = Field(..., min_length=8, description="User's password")
    role: Optional[str] = Field("developer", description="User's role in the system")
    organization: Optional[str] = Field(None, description="User's organization")
    skills: Optional[List[str]] = Field(None, description="List of user's technical skills")
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "email": "developer@example.com",
                "username": "johndoe",
                "full_name": "John Doe",
                "password": "securepassword123",
                "role": "developer",
                "organization": "Tech Corp",
                "skills": ["Node.js", "AWS Lambda", "Docker", "REST APIs"]
            }
        },
    )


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
