import pytest
from pydantic import ValidationError

from backend.app.core.config import (
    DEVELOPMENT_API_KEY,
    DEVELOPMENT_JWT_SECRET,
    Settings,
)


def test_production_settings_reject_sqlite():
    with pytest.raises(ValidationError, match="Production requires a PostgreSQL"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            DATABASE_URL="sqlite:///./returnshield.db",
        )


def test_production_settings_reject_development_credentials():
    with pytest.raises(ValidationError, match="unique JWT_SECRET"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            DATABASE_URL="postgresql+psycopg2://user:password@localhost/returnshield?sslmode=require",
            JWT_SECRET=DEVELOPMENT_JWT_SECRET,
            API_KEY=DEVELOPMENT_API_KEY,
            CORS_ORIGINS="https://customer.example,https://merchant.example",
            ALLOW_MERCHANT_REGISTRATION=False,
        )


def test_production_settings_require_ssl_for_postgres():
    with pytest.raises(ValidationError, match="must enable SSL"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            DATABASE_URL="postgresql+psycopg2://user:password@db.example/returnshield",
            JWT_SECRET="generated-test-jwt-secret-value-0123456789",
            API_KEY="generated-test-api-key-value-0123456789",
            CORS_ORIGINS="https://customer.example,https://merchant.example",
            ALLOW_MERCHANT_REGISTRATION=False,
        )


def test_production_settings_accept_secure_postgres_configuration():
    settings = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        DATABASE_URL="postgresql+psycopg2://user:password@db.example/returnshield?sslmode=require",
        JWT_SECRET="generated-test-jwt-secret-value-0123456789",
        API_KEY="generated-test-api-key-value-0123456789",
        CORS_ORIGINS="https://customer.example,https://merchant.example",
        ALLOW_MERCHANT_REGISTRATION=False,
        EVIDENCE_STORAGE_BACKEND="supabase",
        SUPABASE_S3_ENDPOINT_URL="https://project-ref.storage.supabase.co/storage/v1/s3",
        SUPABASE_S3_REGION="us-east-1",
        SUPABASE_S3_BUCKET="evidence-test",
        SUPABASE_S3_ACCESS_KEY_ID="test-access-key",
        SUPABASE_S3_SECRET_ACCESS_KEY="test-secret-key",
    )

    assert settings.ENVIRONMENT == "production"


def test_production_settings_validate_bootstrap_admin_credentials():
    valid_production_settings = {
        "_env_file": None,
        "ENVIRONMENT": "production",
        "DATABASE_URL": "postgresql+psycopg2://user:password@db.example/returnshield?sslmode=require",
        "JWT_SECRET": "generated-test-jwt-secret-value-0123456789",
        "API_KEY": "generated-test-api-key-value-0123456789",
        "CORS_ORIGINS": "https://customer.example,https://merchant.example",
        "ALLOW_MERCHANT_REGISTRATION": False,
    }

    with pytest.raises(ValidationError, match="Set both bootstrap administrator credentials"):
        Settings(**valid_production_settings, BOOTSTRAP_ADMIN_EMAIL="admin@example.com")

    with pytest.raises(ValidationError, match="12-72 characters"):
        Settings(
            **valid_production_settings,
            BOOTSTRAP_ADMIN_EMAIL="admin@example.com",
            BOOTSTRAP_ADMIN_PASSWORD="short",
        )

    with pytest.raises(ValidationError, match="72 UTF-8 bytes"):
        Settings(
            **valid_production_settings,
            BOOTSTRAP_ADMIN_EMAIL="admin@example.com",
            BOOTSTRAP_ADMIN_PASSWORD="€" * 30,
        )


def test_production_settings_require_supabase_evidence_storage():
    with pytest.raises(ValidationError, match="private Supabase Storage"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            DATABASE_URL="postgresql+psycopg2://user:password@db.example/returnshield?sslmode=require",
            JWT_SECRET="generated-test-jwt-secret-value-0123456789",
            API_KEY="generated-test-api-key-value-0123456789",
            CORS_ORIGINS="https://customer.example,https://merchant.example",
            ALLOW_MERCHANT_REGISTRATION=False,
        )


def test_production_settings_require_supabase_s3_region_and_endpoint():
    with pytest.raises(ValidationError, match="secure Supabase S3 endpoint"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            DATABASE_URL="postgresql+psycopg2://user:password@db.example/returnshield?sslmode=require",
            JWT_SECRET="generated-test-jwt-secret-value-0123456789",
            API_KEY="generated-test-api-key-value-0123456789",
            CORS_ORIGINS="https://customer.example,https://merchant.example",
            ALLOW_MERCHANT_REGISTRATION=False,
            EVIDENCE_STORAGE_BACKEND="supabase",
            SUPABASE_S3_ENDPOINT_URL="http://project-ref.storage.supabase.co/storage/v1/s3",
            SUPABASE_S3_REGION="",
            SUPABASE_S3_BUCKET="evidence-test",
            SUPABASE_S3_ACCESS_KEY_ID="test-access-key",
            SUPABASE_S3_SECRET_ACCESS_KEY="test-secret-key",
        )
