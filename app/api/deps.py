"""FastAPI dependency wiring (composition root).

Concrete implementations are assembled here from settings and exposed to routes
via ``Depends``. Everything is a per-process singleton (``lru_cache``) so we
don't rebuild GCS/Firestore clients or reload templates on every request.
Tests override these via ``app.dependency_overrides``.
"""

from __future__ import annotations

from functools import lru_cache

from fastapi import Depends, Header, HTTPException, status

from app.config.settings import Settings, get_settings
from app.renderer.engine import PDFRenderer
from app.renderer.template_loader import TemplateLoader
from app.services.bulk_service import BulkService
from app.services.certificate_service import CertificateService
from app.storage.base import StorageBackend
from app.storage.factory import build_storage_backend
from app.verification.base import VerificationRepository
from app.verification.factory import build_verification_repository


@lru_cache
def get_renderer() -> PDFRenderer:
    return PDFRenderer()


@lru_cache
def get_template_loader() -> TemplateLoader:
    return TemplateLoader(get_settings().templates_dir)


@lru_cache
def get_storage_backend() -> StorageBackend:
    return build_storage_backend(get_settings())


@lru_cache
def get_verification_repository() -> VerificationRepository:
    return build_verification_repository(get_settings())


@lru_cache
def get_certificate_service() -> CertificateService:
    return CertificateService(
        renderer=get_renderer(),
        template_loader=get_template_loader(),
        storage=get_storage_backend(),
        verification=get_verification_repository(),
        settings=get_settings(),
    )


@lru_cache
def get_bulk_service() -> BulkService:
    return BulkService(
        certificates=get_certificate_service(),
        storage=get_storage_backend(),
    )


def require_api_key(
    settings: Settings = Depends(get_settings),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> None:
    """Guard routes with a shared API key when one is configured.

    If ``CERT_API_KEY`` is empty, key checking is disabled (rely on Cloud Run
    IAM instead). When set, the ``X-API-Key`` header must match.
    """
    if not settings.api_key:
        return
    if x_api_key != settings.api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key.",
        )
