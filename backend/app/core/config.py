from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "AI Career Platform"
    APP_ENV: str = "development"
    APP_BASE_URL: str = "http://localhost:5173"
    API_PREFIX: str = "/api/v1"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    DATABASE_URL: str = "sqlite+aiosqlite:///./data/ai_career.db"

    JWT_SECRET_KEY: str = "replace-with-a-32-plus-char-random-secret-key-for-dev"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14

    OTP_PROVIDER: str = "dev_console"  # dev_console | email_smtp | twilio | msg91 | webhook
    OTP_LENGTH: int = 6
    OTP_TTL_SECONDS: int = 300
    OTP_MAX_ATTEMPTS: int = 5
    OTP_RATE_LIMIT_PER_HOUR: int = 10

    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_USE_TLS: bool = True

    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_FROM_NUMBER: str = ""
    MSG91_AUTH_KEY: str = ""
    MSG91_TEMPLATE_ID: str = ""
    OTP_WEBHOOK_URL: str = ""

    LLM_PROVIDER: str = "gemini"  # gemini | openai | openai_compatible
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = ""
    LLM_FAST_MODEL: str = "gemini-2.5-flash"
    LLM_REASONING_MODEL: str = "gemini-2.5-pro"
    LLM_TIMEOUT_SECONDS: int = 45
    ALLOW_STRUCTURED_LOCAL_FALLBACK: bool = True

    STORAGE_PROVIDER: str = "local"  # local | s3
    LOCAL_UPLOAD_DIR: str = "./data/uploads"
    MAX_RESUME_SIZE_MB: int = 5
    S3_BUCKET: str = ""
    S3_REGION: str = ""
    S3_ENDPOINT_URL: str = ""
    S3_ACCESS_KEY_ID: str = ""
    S3_SECRET_ACCESS_KEY: str = ""

    SANDBOX_TIMEOUT_SECONDS: int = 5
    SANDBOX_MAX_OUTPUT_BYTES: int = 65536
    SANDBOX_WORK_DIR: str = "./data/sandbox"

    FREE_MONTHLY_ASSESSMENT_LIMIT: int = 25
    DEFAULT_PREFERRED_LANGUAGE: str = "en"
    KNOWLEDGE_DIR: str = str(ROOT_DIR / "knowledge")

    # YouTube ToS-Safe Study Player & AI Curation
    YOUTUBE_API_KEY: str = ""
    MIN_VIDEO_WATCH_RATIO: float = 0.85
    MIN_VIDEO_COMPLETENESS_SCORE: int = 75
    VIDEO_BUCKET_SECONDS: int = 5

    @field_validator("APP_ENV")
    @classmethod
    def validate_env(cls, v: str) -> str:
        allowed = {"development", "staging", "production", "test"}
        val = v.lower().strip()
        if val not in allowed:
            raise ValueError(f"APP_ENV must be one of {allowed}")
        return val

    @model_validator(mode="after")
    def validate_production_invariants(self) -> "Settings":
        if self.APP_ENV == "production":
            if self.OTP_PROVIDER == "dev_console":
                raise ValueError("OTP_PROVIDER=dev_console is strictly forbidden in production")
            if len(self.JWT_SECRET_KEY) < 32 or "replace-with" in self.JWT_SECRET_KEY:
                raise ValueError("JWT_SECRET_KEY must be a strong 32+ character secret in production")
            if self.OTP_PROVIDER == "email_smtp" and (not self.SMTP_HOST or not self.SMTP_FROM_EMAIL):
                raise ValueError("SMTP_HOST and SMTP_FROM_EMAIL are required when OTP_PROVIDER=email_smtp")
            if self.ALLOW_STRUCTURED_LOCAL_FALLBACK:
                raise ValueError("ALLOW_STRUCTURED_LOCAL_FALLBACK must be false in production")
        return self

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
