from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "VaultSense"
    APP_ENV: str = "development"
    DEBUG: bool = False

    # Security
    JWT_SECRET_KEY: str = "dev-only-vaultsense-jwt-secret-change-in-prod-32chars"
    JWT_REFRESH_SECRET_KEY: str = "dev-only-vaultsense-refresh-secret-change-in-prod-32chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"
    FRONTEND_URL: str = ""
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    CORS_ORIGIN_REGEX: str = r"^https://[a-zA-Z0-9-]+\.vercel\.app$"

    # Rate Limiting
    AUTH_RATE_LIMIT_MAX_ATTEMPTS: int = 10
    AUTH_RATE_LIMIT_WINDOW_SECONDS: int = 300

    # Database
    MONGODB_URI: str = "mongodb://localhost:27017"
    MONGODB_DB_NAME: str = "vaultsense"

    # Storage
    UPLOAD_DIR: str = "./data/uploads"
    REPORTS_DIR: str = "./data/reports"
    ML_ARTIFACTS_DIR: str = "./data/ml_artifacts"
    MAX_UPLOAD_SIZE_MB: int = 10

    # Optional LLM
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = "https://api.openai.com/v1"
    LLM_MODEL: str = "gpt-4o-mini"

    # Optional Supabase OAuth Verification
    SUPABASE_URL: str = ""
    SUPABASE_ANON_KEY: str = ""
    SUPABASE_JWT_SECRET: str = ""

    @property
    def cors_origin_list(self) -> List[str]:
        origins = [o.strip().rstrip("/") for o in self.CORS_ORIGINS.split(",") if o.strip()]
        if self.FRONTEND_URL.strip():
            frontend = self.FRONTEND_URL.strip().rstrip("/")
            if frontend not in origins:
                origins.append(frontend)
        return origins

    @property
    def effective_cookie_secure(self) -> bool:
        return True if self.APP_ENV.lower() == "production" else self.COOKIE_SECURE

    @property
    def effective_cookie_samesite(self) -> str:
        samesite = self.COOKIE_SAMESITE.strip().lower()
        if self.APP_ENV.lower() == "production" and samesite == "lax":
            return "none"
        return samesite

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    def ensure_directories(self) -> None:
        for path_str in (self.UPLOAD_DIR, self.REPORTS_DIR, self.ML_ARTIFACTS_DIR):
            Path(path_str).mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_directories()
    return settings
