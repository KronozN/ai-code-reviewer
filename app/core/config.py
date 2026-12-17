"""
Application configuration settings
"""

import logging
import secrets
from typing import Annotated, List, Optional

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# Values that must never sign tokens outside local development
INSECURE_SECRET_KEYS = {
    "",
    "your-secret-key-here-change-in-production",
    "change-me",
    "secret",
}
MIN_SECRET_KEY_LENGTH = 32
ALLOWED_JWT_ALGORITHMS = {"HS256", "HS384", "HS512"}

# Languages the review pipeline understands (frontend list + preprocessor map)
SUPPORTED_LANGUAGES = (
    "python", "javascript", "typescript", "nodejs", "lambda", "docker",
    "yaml", "json", "vue", "java", "go", "rust", "php", "ruby",
)

CommaList = Annotated[List[str], NoDecode]


class Settings(BaseSettings):
    """Application settings"""

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=True, extra="ignore")

    # Application
    APP_NAME: str = "AI Code Reviewer"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    ENVIRONMENT: str = "production"  # production | staging | development | test

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    WORKERS: int = 4
    FRONTEND_URL: str = "http://localhost:3000"

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./ai_code_reviewer.db"
    DATABASE_POOL_SIZE: int = 20
    DATABASE_MAX_OVERFLOW: int = 30

    # Redis (optional: rate limits and caches fall back to in-process memory)
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_POOL_SIZE: int = 10

    # Security
    SECRET_KEY: str = ""
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # LLM
    LLM_MODEL_NAME: str = "Qwen/Qwen2.5-Coder-1.5B-Instruct"
    LLM_MAX_LENGTH: int = 1024
    LLM_TEMPERATURE: float = 0.7
    LLM_TOP_P: float = 0.9

    # Input limits
    MAX_CODE_CHARS: int = 100_000          # longest code_content accepted for review
    MAX_REQUEST_BYTES: int = 1_048_576     # hard cap on any request body (1 MiB)

    # Rate limiting (requests per minute per client)
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_AUTH_PER_MINUTE: int = 10   # login + register, per IP
    RATE_LIMIT_REVIEW_PER_MINUTE: int = 5  # LLM-backed review, per user
    RATE_LIMIT_SUGGEST_PER_MINUTE: int = 30  # unauthenticated suggest, per IP
    RATE_LIMIT_PER_MINUTE: int = 100
    RATE_LIMIT_PER_HOUR: int = 1000

    # Caching
    REVIEW_CACHE_TTL_SECONDS: int = 86_400  # identical code + language reuse the analysis
    REVIEW_CACHE_MAX_ITEMS: int = 512       # in-process cache size when Redis is absent

    # External Services
    GITHUB_API_TOKEN: Optional[str] = None
    GITLAB_API_TOKEN: Optional[str] = None

    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"

    # File Upload
    MAX_FILE_SIZE: int = 10485760  # 10MB
    ALLOWED_FILE_TYPES: CommaList = [".js", ".ts", ".py", ".dockerfile", ".yml", ".yaml", ".json"]

    # Monitoring
    ENABLE_METRICS: bool = True
    METRICS_PORT: int = 9090

    # API docs (/docs, /redoc, /openapi.json); defaults to off in production
    ENABLE_DOCS: Optional[bool] = None

    # CORS / hosts. Auth uses bearer tokens, not cookies, so credentials stay off.
    ALLOWED_ORIGINS: CommaList = ["http://localhost:3000"]
    ALLOWED_HOSTS: CommaList = ["*"]

    @field_validator("ALLOWED_ORIGINS", "ALLOWED_HOSTS", "ALLOWED_FILE_TYPES", mode="before")
    @classmethod
    def parse_list(cls, v):
        if isinstance(v, str):
            return [i.strip() for i in v.split(",") if i.strip()]
        return v

    @field_validator("ALGORITHM")
    @classmethod
    def check_algorithm(cls, v: str) -> str:
        if v not in ALLOWED_JWT_ALGORITHMS:
            raise ValueError(f"ALGORITHM must be one of {sorted(ALLOWED_JWT_ALGORITHMS)}")
        return v

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() in {"production", "prod", "staging"}

    @property
    def docs_enabled(self) -> bool:
        return self.ENABLE_DOCS if self.ENABLE_DOCS is not None else not self.is_production

    @model_validator(mode="after")
    def check_allowed_hosts(self):
        """SECURITY: in production the Host header must be checked (blocks Host-header
        poisoning and DNS rebinding); a wildcard is refused at startup."""
        if self.is_production and (not self.ALLOWED_HOSTS or "*" in self.ALLOWED_HOSTS):
            raise ValueError(
                "ALLOWED_HOSTS must list the API's real host names in production (no '*'), "
                "e.g. ALLOWED_HOSTS=api.example.com"
            )
        return self

    @model_validator(mode="after")
    def check_secret_key(self):
        weak = (
            self.SECRET_KEY in INSECURE_SECRET_KEYS
            or len(self.SECRET_KEY) < MIN_SECRET_KEY_LENGTH
        )
        if not weak:
            return self
        if self.is_production:
            raise ValueError(
                "SECRET_KEY is missing or weak (needs >= 32 chars). Anyone could forge "
                "login tokens. Set it in .env, e.g. "
                "SECRET_KEY=$(python -c 'import secrets; print(secrets.token_urlsafe(48))'), "
                "or set ENVIRONMENT=development for a throwaway per-process key."
            )
        # Development: random per-process key. Tokens stop working after a restart.
        self.SECRET_KEY = secrets.token_urlsafe(48)
        logging.getLogger(__name__).warning(
            "SECRET_KEY not set; using a random development key (tokens reset on restart)"
        )
        return self


# Create settings instance
settings = Settings()
