"""Build the configured verification repository from settings."""

from __future__ import annotations

from app.config.settings import Settings, VerificationBackendType
from app.verification.base import VerificationRepository
from app.verification.memory import InMemoryRepository


def build_verification_repository(settings: Settings) -> VerificationRepository:
    backend = settings.verification_backend
    if backend is VerificationBackendType.MEMORY:
        return InMemoryRepository()
    if backend is VerificationBackendType.FIRESTORE:
        from app.verification.firestore_repo import FirestoreRepository  # noqa: PLC0415

        return FirestoreRepository(
            collection=settings.firestore_collection,
            project=settings.gcp_project or None,
        )
    raise ValueError(f"Unknown verification backend: {backend}")
