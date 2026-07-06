"""FastAPI application factory.

Wires routers and cross-cutting concerns. Business logic lives in services;
this module only assembles the HTTP surface.
"""

from __future__ import annotations

import os

from fastapi import FastAPI

from app import __version__
from app.api.routes import certificates, health, verification
from app.config.settings import get_settings


def _apply_google_credentials(cred_path: str) -> None:
    """Point the google client libraries at a service-account key file.

    Only sets the variable if the caller configured a path and the OS env var
    isn't already set (Cloud Run sets it implicitly via the attached SA).
    """
    if cred_path and not os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"):
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = cred_path


def create_app() -> FastAPI:
    settings = get_settings()
    _apply_google_credentials(settings.google_application_credentials)
    app = FastAPI(
        title="Certificate Generation Service",
        version=__version__,
        description=(
            "Config-driven PDF certificate generation with pluggable storage "
            "and verification backends."
        ),
        debug=settings.debug,
    )

    app.include_router(health.router)
    app.include_router(certificates.router)
    app.include_router(verification.router)
    return app


app = create_app()
