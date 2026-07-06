"""Typed application configuration.

All configuration flows through this single object. Nothing in the codebase
reads ``os.environ`` directly, and there are no module-level mutable globals
like the old script's ``UNIVERSITY = ...``. Settings are injected via the
FastAPI dependency in ``app.api.deps.get_settings``.
"""

from __future__ import annotations

from enum import Enum
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class StorageBackendType(str, Enum):
    INLINE = "inline"   # return PDF bytes in the response (base64)
    LOCAL = "local"     # write to a local directory
    GCS = "gcs"         # upload to Google Cloud Storage, return signed URL


class VerificationBackendType(str, Enum):
    MEMORY = "memory"       # in-process dict (dev / tests)
    FIRESTORE = "firestore"  # Google Firestore


# Repository root: .../certificate-service
_BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Application settings, populated from environment variables / .env.

    Every field has a sensible default so the service boots locally with zero
    configuration (inline storage + in-memory verification).
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="CERT_",
        extra="ignore",
    )

    # --- General ---
    app_name: str = "certificate-service"
    environment: str = "development"
    debug: bool = False

    # --- Security / auth ---
    # Shared API key required in the `X-API-Key` header. If empty, key auth is
    # disabled (useful for local dev or when relying solely on Cloud Run IAM).
    api_key: str = ""

    # --- Templates & rendering ---
    templates_dir: Path = _BASE_DIR / "app" / "templates"
    default_template: str = "default"
    # Public base used to build the verification URL placeholder.
    verify_base_url: str = "https://ladder1.ai/verify/"

    # --- Storage ---
    storage_backend: StorageBackendType = StorageBackendType.INLINE
    local_storage_dir: Path = _BASE_DIR / "generated"
    gcs_bucket: str = ""
    gcs_prefix: str = "certificates"
    signed_url_expiry_seconds: int = 3600

    # --- Verification store ---
    verification_backend: VerificationBackendType = VerificationBackendType.MEMORY
    gcp_project: str = ""
    firestore_collection: str = "certificates"

    # --- Google credentials ---
    # Path to a service-account key JSON. When set, it is exported as
    # GOOGLE_APPLICATION_CREDENTIALS at startup so the google client libraries
    # pick it up. Leave empty on Cloud Run (uses the attached service account).
    google_application_credentials: str = ""

    # --- Bulk ---
    max_bulk_records: int = Field(default=500, ge=1, le=10_000)

    @property
    def base_dir(self) -> Path:
        return _BASE_DIR


@lru_cache
def get_settings() -> Settings:
    """Cached accessor so the same Settings instance is reused per process."""
    return Settings()
