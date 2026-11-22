
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def get_database_url():
    database_url = os.getenv(
        "DATABASE_URL",
        "sqlite:///doubt_solving.db"
    )

    # Use Psycopg 3 for PostgreSQL connections.
    if database_url.startswith("postgres://"):
        database_url = database_url.replace(
            "postgres://",
            "postgresql+psycopg://",
            1
        )
    elif database_url.startswith("postgresql://"):
        database_url = database_url.replace(
            "postgresql://",
            "postgresql+psycopg://",
            1
        )

    return database_url


class Config:
    SECRET_KEY = os.getenv(
        "SECRET_KEY",
        "dev-only-change-this-secret-key"
    )

    SQLALCHEMY_DATABASE_URI = get_database_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True
    }

    WTF_CSRF_ENABLED = True

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = (
        os.getenv("COOKIE_SECURE", "false").lower() == "true"
    )

    REMEMBER_COOKIE_HTTPONLY = True

    MAX_CONTENT_LENGTH = 2 * 1024 * 1024

    SMTP_HOST = os.getenv("SMTP_HOST")
    SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USERNAME = os.getenv("SMTP_USERNAME")
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")
    SMTP_FROM = (
        os.getenv("SMTP_FROM")
        or os.getenv("SMTP_USERNAME")
        or "noreply@example.com"
    )
    SMTP_USE_TLS = (
        os.getenv("SMTP_USE_TLS", "true").lower() == "true"
    )

    ALLOWED_EMAIL_DOMAINS = [
        x.strip().lower()
        for x in os.getenv("ALLOWED_EMAIL_DOMAINS", "").split(",")
        if x.strip()
    ]

    RATELIMIT_STORAGE_URI = os.getenv(
        "RATELIMIT_STORAGE_URI",
        "memory://"
    )
