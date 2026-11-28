import os
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    PROJECT_NAME: str = "ReplyPilot API"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    APP_BASE_URL: str = "http://localhost:8000"
    WEB_BASE_URL: str = "http://localhost:3000"
    ENABLE_BACKGROUND_AUTOMATION: bool = True
    POLL_INTERVAL_SECONDS: int = 300
    PUBLISH_SCAN_INTERVAL_SECONDS: int = 60

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./replypilot.db"
    SYNC_DATABASE_URL: str = "sqlite:///./replypilot.db"

    # Security & JWT
    SECRET_KEY: str = "dev-insecure-secret-key-must-be-changed-in-production-32-chars-min"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

    # 32-byte base64 encoded encryption key for Google OAuth refresh tokens
    TOKEN_ENCRYPTION_KEY: str = "MDEyMzQ1Njc4OTAxMjM0NTY3ODkwMTIzNDU2Nzg5MDE="

    # Google Business Profile OAuth
    GOOGLE_PROVIDER: str = "live"
    USE_MOCK_GOOGLE: bool = False
    GOOGLE_CLIENT_ID: Optional[str] = None
    GOOGLE_CLIENT_SECRET: Optional[str] = None
    GOOGLE_REDIRECT_URI: str = "http://localhost:8000/api/v1/google/callback"
    GOOGLE_PUBSUB_TOPIC: Optional[str] = None

    # AI Engine
    REPLYPILOT_LLM_PROVIDER: str = "gemini"
    GEMINI_API_KEY: Optional[str] = None
    ANTHROPIC_API_KEY: Optional[str] = None
    MODEL_CLASSIFY: str = "gemini-2.5-flash"
    MODEL_GENERATE: str = "gemini-2.5-flash"
    MODEL_CRITIC: str = "gemini-2.5-flash"
    USE_MOCK_LLM: bool = False

    # Multi-tenancy
    ENFORCE_RLS: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

settings = Settings()
