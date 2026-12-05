from pathlib import Path
from typing import List
from urllib.parse import parse_qs, urlsplit
from pydantic import EmailStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEVELOPMENT_JWT_SECRET = "returnshield_super_secure_dev_jwt_secret_key_2026_change_in_prod"
DEVELOPMENT_API_KEY = "rs_live_demo_merchant_secret_key_12345"


class Settings(BaseSettings):
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    PROJECT_NAME: str = "Return Shield API"
    API_V1_PREFIX: str = "/api/v1"

    # Database Configuration (PostgreSQL in production, SQLite fallback for local dev)
    DATABASE_URL: str = "sqlite:///./returnshield.db"

    # Security & Auth
    JWT_SECRET: str = DEVELOPMENT_JWT_SECRET
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    API_KEY: str = DEVELOPMENT_API_KEY
    ALLOW_MERCHANT_REGISTRATION: bool = True
    BOOTSTRAP_ADMIN_EMAIL: EmailStr | None = None
    BOOTSTRAP_ADMIN_PASSWORD: str | None = None

    # CORS
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:5174,http://localhost:3000,http://127.0.0.1:5173,http://127.0.0.1:5174"

    # Risk Engine Configuration (Phase 2 readiness)
    RISK_LOW_THRESHOLD: int = 35
    RISK_HIGH_THRESHOLD: int = 70

    # Evidence storage (local for development, private Supabase Storage in production)
    EVIDENCE_STORAGE_BACKEND: str = "local"
    MAX_EVIDENCE_FILE_SIZE_BYTES: int = 10 * 1024 * 1024
    SUPABASE_S3_ENDPOINT_URL: str = ""
    SUPABASE_S3_REGION: str = ""
    SUPABASE_S3_BUCKET: str = ""
    SUPABASE_S3_ACCESS_KEY_ID: str = ""
    SUPABASE_S3_SECRET_ACCESS_KEY: str = ""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def validate_production_settings(self):
        if self.EVIDENCE_STORAGE_BACKEND.lower() not in {"local", "supabase"}:
            raise ValueError("EVIDENCE_STORAGE_BACKEND must be either 'local' or 'supabase'.")
        if self.MAX_EVIDENCE_FILE_SIZE_BYTES <= 0:
            raise ValueError("MAX_EVIDENCE_FILE_SIZE_BYTES must be positive.")
        if self.ENVIRONMENT.lower() not in {"production", "prod"}:
            return self

        if not self.DATABASE_URL.startswith(("postgresql://", "postgresql+psycopg2://")):
            raise ValueError("Production requires a PostgreSQL DATABASE_URL.")
        ssl_modes = parse_qs(urlsplit(self.DATABASE_URL).query).get("sslmode", [])
        if not ssl_modes or ssl_modes[0] not in {"require", "verify-ca", "verify-full"}:
            raise ValueError("Production PostgreSQL DATABASE_URL must enable SSL.")
        if self.JWT_SECRET == DEVELOPMENT_JWT_SECRET or len(self.JWT_SECRET) < 32:
            raise ValueError("Production requires a unique JWT_SECRET of at least 32 characters.")
        if self.API_KEY == DEVELOPMENT_API_KEY or len(self.API_KEY) < 32:
            raise ValueError("Production requires a unique API_KEY of at least 32 characters.")
        if self.ALLOW_MERCHANT_REGISTRATION:
            raise ValueError("Public merchant registration must be disabled in production.")
        if (self.BOOTSTRAP_ADMIN_EMAIL is None) != (self.BOOTSTRAP_ADMIN_PASSWORD is None):
            raise ValueError("Set both bootstrap administrator credentials or neither.")
        if self.BOOTSTRAP_ADMIN_PASSWORD is not None:
            if not 12 <= len(self.BOOTSTRAP_ADMIN_PASSWORD) <= 72:
                raise ValueError("Bootstrap administrator password must contain 12-72 characters.")
            if len(self.BOOTSTRAP_ADMIN_PASSWORD.encode("utf-8")) > 72:
                raise ValueError("Bootstrap administrator password must be no more than 72 UTF-8 bytes.")

        origins = self.cors_origins_list
        if not origins or "*" in origins:
            raise ValueError("Production CORS_ORIGINS must contain explicit frontend origins.")
        if any("localhost" in origin or "127.0.0.1" in origin for origin in origins):
            raise ValueError("Production CORS_ORIGINS must not contain local development origins.")
        if self.EVIDENCE_STORAGE_BACKEND.lower() != "supabase":
            raise ValueError("Production requires private Supabase Storage evidence storage.")
        if not all(
            (
                self.SUPABASE_S3_ENDPOINT_URL.startswith("https://"),
                "/storage/v1/s3" in self.SUPABASE_S3_ENDPOINT_URL,
                self.SUPABASE_S3_REGION.strip(),
                self.SUPABASE_S3_BUCKET.strip(),
                self.SUPABASE_S3_ACCESS_KEY_ID.strip(),
                self.SUPABASE_S3_SECRET_ACCESS_KEY.strip(),
            )
        ):
            raise ValueError(
                "Production requires a secure Supabase S3 endpoint, region, bucket, and access credentials."
            )
        return self

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


settings = Settings()
