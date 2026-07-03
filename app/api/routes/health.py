"""Health & readiness endpoint (unauthenticated, for Cloud Run probes)."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_settings, get_template_loader
from app.config.settings import Settings
from app.renderer.template_loader import TemplateLoader

router = APIRouter(tags=["health"])


@router.get("/health")
def health(
    settings: Settings = Depends(get_settings),
    templates: TemplateLoader = Depends(get_template_loader),
) -> dict:
    return {
        "status": "ok",
        "app": settings.app_name,
        "environment": settings.environment,
        "storage_backend": settings.storage_backend.value,
        "verification_backend": settings.verification_backend.value,
        "templates": templates.available(),
    }
