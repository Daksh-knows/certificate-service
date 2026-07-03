"""FastAPI application factory.

Wires routers and cross-cutting concerns. Business logic lives in services;
this module only assembles the HTTP surface.
"""

from __future__ import annotations

from fastapi import FastAPI

from app import __version__
from app.api.routes import certificates, health, verification
from app.config.settings import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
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
