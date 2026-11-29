"""Runtime configuration with fail-closed production checks."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str
    app_signing_secret: str
    blob_read_write_token: str
    gemini_api_key: str
    ai_model: str
    demo_mode: bool
    is_vercel: bool
    is_production: bool
    allow_sqlite_test: bool
    allow_memory_blob_test: bool
    ai_external_enabled: bool
    google_client_id: str
    google_client_secret: str
    google_redirect_uri: str


def get_settings() -> Settings:
    is_vercel = os.getenv("VERCEL") == "1"
    environment = os.getenv("ENVIRONMENT", "development").strip().lower()
    is_production = is_vercel or environment in ("production", "prod")
    is_test = os.getenv("OFFERTRUST_TEST") == "1"
    allow_sqlite_test = os.getenv("ALLOW_SQLITE_TEST") == "1" and not is_production
    allow_memory_blob_test = os.getenv("ALLOW_MEMORY_BLOB_TEST") == "1" and not is_production

    database_url = os.getenv("DATABASE_URL", "").strip()
    if is_production and not database_url.startswith(("postgres://", "postgresql://")):
        raise RuntimeError("DATABASE_URL must be configured as PostgreSQL in Vercel production.")
    if not database_url and not allow_sqlite_test:
        database_url = ""

    signing_secret = os.getenv("APP_SIGNING_SECRET", "").strip()
    if is_production:
        if len(signing_secret) < 32:
            raise RuntimeError("APP_SIGNING_SECRET (>= 32 chars) is required in Vercel production.")
        if signing_secret in {
            "replace_with_32_byte_random_hex",
            "local-dev-ephemeral-signing-secret-do-not-use-in-prod-0001",
        }:
            raise RuntimeError("APP_SIGNING_SECRET cannot use a known development default.")
    elif not signing_secret:
        if allow_sqlite_test or is_test:
            signing_secret = "test-only-ephemeral-signing-secret-not-for-deployment"
        else:
            signing_secret = "local-dev-ephemeral-signing-secret-do-not-use-in-prod-0001"

    demo_mode = os.getenv("DEMO_MODE", "false").strip().lower() == "true"
    if demo_mode and is_production:
        raise RuntimeError("DEMO_MODE is prohibited in Vercel production.")

    if is_production:
        if allow_sqlite_test:
            raise RuntimeError("ALLOW_SQLITE_TEST is prohibited in production.")
        if allow_memory_blob_test:
            raise RuntimeError("ALLOW_MEMORY_BLOB_TEST is prohibited in production.")
        if not os.getenv("BLOB_READ_WRITE_TOKEN", "").strip():
            raise RuntimeError("BLOB_READ_WRITE_TOKEN is required in production.")

    return Settings(
        database_url=database_url,
        app_signing_secret=signing_secret,
        blob_read_write_token=os.getenv("BLOB_READ_WRITE_TOKEN", "").strip(),
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        ai_model=os.getenv("AI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash",
        demo_mode=demo_mode,
        is_vercel=is_vercel,
        is_production=is_production,
        allow_sqlite_test=allow_sqlite_test,
        allow_memory_blob_test=allow_memory_blob_test,
        ai_external_enabled=os.getenv("AI_EXTERNAL_ANALYSIS", "false").strip().lower() == "true",
        google_client_id=os.getenv("GOOGLE_CLIENT_ID", "").strip(),
        google_client_secret=os.getenv("GOOGLE_CLIENT_SECRET", "").strip(),
        google_redirect_uri=os.getenv("GOOGLE_REDIRECT_URI", "").strip(),
    )
