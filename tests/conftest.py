"""Shared test fixtures."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.api import deps
from app.config.settings import Settings
from app.main import create_app


@pytest.fixture
def settings() -> Settings:
    # Defaults: inline storage + in-memory verification, no API key.
    return Settings(api_key="")


@pytest.fixture
def client(settings) -> TestClient:
    # Reset cached singletons so each test gets a fresh in-memory store.
    for provider in (
        deps.get_renderer,
        deps.get_template_loader,
        deps.get_storage_backend,
        deps.get_verification_repository,
        deps.get_certificate_service,
        deps.get_bulk_service,
    ):
        provider.cache_clear()

    app = create_app()
    app.dependency_overrides[deps.get_settings] = lambda: settings
    from app.config.settings import get_settings
    app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app)
