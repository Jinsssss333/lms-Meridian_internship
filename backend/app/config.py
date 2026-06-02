from pydantic_settings import BaseSettings
from pydantic import AnyHttpUrl, field_validator
from typing import List, Optional
import os


class Settings(BaseSettings):
    # App
    APP_NAME: str = "Lead Management System"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    FRONTEND_URL: str = "http://localhost:5173"
    ALLOWED_ORIGINS: str = "http://localhost:5173,http://localhost:3000"

    # Database
    DATABASE_URL: str
    DATABASE_SYNC_URL: Optional[str] = None

    # Redis / Celery
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"

    # Auth
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # OTP (2FA)
    OTP_EXPIRE_SECONDS: int = 300          # 5-minute TTL
    OTP_REDIS_PREFIX: str = "lms:otp:"    # Redis key prefix
    OTP_MAX_ATTEMPTS: int = 3             # Block after N wrong attempts

    # Twilio
    TWILIO_ACCOUNT_SID: Optional[str] = None
    TWILIO_AUTH_TOKEN: Optional[str] = None
    TWILIO_FROM_NUMBER: Optional[str] = None
    TWILIO_WHATSAPP_NUMBER: Optional[str] = None

    # Resend
    RESEND_API_KEY: Optional[str] = None
    FROM_EMAIL: str = "noreply@lms.local"

    # Pipeline Config
    FUZZY_MATCH_THRESHOLD: int = 90
    LEAD_SCORE_HOT_THRESHOLD: int = 70
    LEAD_SCORE_WARM_THRESHOLD: int = 40
    PAID_LEAD_SLA_MINUTES: int = 5
    PAID_LEAD_AUTO_FLAG_MINUTES: int = 60

    # Webhook
    WEBHOOK_SECRET: Optional[str] = None
    WEBHOOK_TIMEOUT_SECONDS: int = 10

    # Digest
    DAILY_DIGEST_HOUR: int = 7
    DAILY_DIGEST_MINUTE: int = 0
    DAILY_DIGEST_TIMEZONE: str = "Asia/Kolkata"

    @property
    def allowed_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",")]

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
