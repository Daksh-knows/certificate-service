"""Template discovery, loading, validation and caching.

A template is a directory under the templates root:

    templates/<name>/
        template.json     # layout config (parsed into layout.Template)
        background.png     # the fixed background image
        fonts/*.ttf        # TTF fonts referenced by template.json

The loader reads & validates the JSON, reads the background bytes, and
registers the template's fonts with the global font registry. Results are
cached so repeated renders don't re-read disk. The engine stays pure: it
receives a validated config plus background bytes.
"""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError

from app.renderer.fonts import font_registry
from app.renderer.layout import Template


class TemplateNotFoundError(FileNotFoundError):
    """Raised when a template directory or its config does not exist."""


class TemplateConfigError(ValueError):
    """Raised when template.json is missing/invalid."""


@dataclass(frozen=True)
class LoadedTemplate:
    """Everything the engine needs to render, resolved from disk."""

    config: Template
    background: bytes
    directory: Path


class TemplateLoader:
    """Loads and caches templates from a root directory."""

    def __init__(self, templates_dir: Path) -> None:
        self._root = Path(templates_dir)
        self._cache: dict[str, LoadedTemplate] = {}
        self._lock = threading.Lock()

    def available(self) -> list[str]:
        """Names of all templates that contain a template.json."""
        if not self._root.is_dir():
            return []
        return sorted(
            p.name for p in self._root.iterdir()
            if (p / "template.json").is_file()
        )

    def load(self, name: str) -> LoadedTemplate:
        """Load a template by name, using the cache when possible."""
        with self._lock:
            cached = self._cache.get(name)
            if cached is not None:
                return cached
            loaded = self._load_from_disk(name)
            self._cache[name] = loaded
            return loaded

    def clear_cache(self) -> None:
        with self._lock:
            self._cache.clear()

    # ------------------------------------------------------------------ #
    def _load_from_disk(self, name: str) -> LoadedTemplate:
        directory = self._root / name
        config_path = directory / "template.json"
        if not config_path.is_file():
            raise TemplateNotFoundError(
                f"Template '{name}' not found at {config_path}"
            )

        try:
            raw = json.loads(config_path.read_text(encoding="utf-8"))
            config = Template.model_validate(raw)
        except (json.JSONDecodeError, ValidationError) as exc:
            raise TemplateConfigError(
                f"Invalid template.json for '{name}': {exc}"
            ) from exc

        background_path = directory / config.background
        if not background_path.is_file():
            raise TemplateNotFoundError(
                f"Background '{config.background}' missing for template '{name}'"
            )
        background = background_path.read_bytes()

        # Register fonts (idempotent). Paths are relative to the template dir.
        for font in config.fonts:
            font_registry.register(font.name, directory / font.file)

        return LoadedTemplate(
            config=config, background=background, directory=directory
        )
