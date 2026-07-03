"""Build the configured storage backend from settings."""

from __future__ import annotations

from app.config.settings import Settings, StorageBackendType
from app.storage.base import StorageBackend
from app.storage.inline import InlineStorage
from app.storage.local import LocalStorage


def build_storage_backend(settings: Settings) -> StorageBackend:
    backend = settings.storage_backend
    if backend is StorageBackendType.INLINE:
        return InlineStorage()
    if backend is StorageBackendType.LOCAL:
        return LocalStorage(settings.local_storage_dir)
    if backend is StorageBackendType.GCS:
        # Imported here so GCS deps stay optional for inline/local deployments.
        from app.storage.gcs import GCSStorage  # noqa: PLC0415

        return GCSStorage(
            bucket=settings.gcs_bucket,
            prefix=settings.gcs_prefix,
            signed_url_expiry_seconds=settings.signed_url_expiry_seconds,
            project=settings.gcp_project or None,
        )
    raise ValueError(f"Unknown storage backend: {backend}")
