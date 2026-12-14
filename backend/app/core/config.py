from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration settings loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "SWAYAM"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    DATABASE_URL: str
    API_V1_PREFIX: str = "/api/v1"

    # Security & JWT Authentication
    SECRET_KEY: str = "swayam-insecure-dev-secret-key-change-in-production-min32bytes"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

    # Media & File Uploads
    UPLOAD_DIR: str = "uploads"
    UPLOAD_URL_PREFIX: str = "/uploads"
    MAX_UPLOAD_SIZE_BYTES: int = 5 * 1024 * 1024  # 5 MB

    # AI & Model Configuration
    AI_ENABLED: bool = True
    AI_MODEL_PATH: str | None = None
    AI_MOCK_MODE: bool = False
    AI_SEVERITY_ENABLED: bool = True
    AI_SEVERITY_PROVIDER: str = "hybrid"  # "local", "gemini", or "hybrid"
    GEMINI_API_KEY: str | None = None
    GEMINI_MODEL: str = "gemini-2.5-flash"
    AI_SEVERITY_TIMEOUT_SECONDS: float = 2.5

    # Push Notifications Configuration
    PUSH_ENABLED: bool = False
    PUSH_PROVIDER: str = "mock"
    FIREBASE_CREDENTIALS_PATH: str | None = None

    # SMS Notifications Configuration
    SMS_ENABLED: bool = False
    SMS_PROVIDER: str = "mock"
    SMS_SENDER_ID: str | None = None
    TWILIO_ACCOUNT_SID: str | None = None
    TWILIO_AUTH_TOKEN: str | None = None
    TWILIO_FROM_NUMBER: str | None = None
    FAST2SMS_API_KEY: str | None = None

    # Phase 14: Volunteer Matching Configuration
    VOLUNTEER_MATCHING_ENABLED: bool = True
    VOLUNTEER_DEFAULT_SEARCH_RADIUS_KM: float = 15.0
    VOLUNTEER_EXTENDED_SEARCH_RADIUS_KM: float = 30.0
    VOLUNTEER_LOCATION_STALE_HOURS: int = 24
    VOLUNTEER_MIN_MATCH_CAP: int = 1
    VOLUNTEER_MAX_MATCH_CAP: int = 10




@lru_cache
def get_settings() -> Settings:
    """Create and cache a singleton Settings instance."""
    return Settings()


settings: Settings = get_settings()
