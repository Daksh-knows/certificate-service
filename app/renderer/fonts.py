"""Font registration.

ReportLab registers fonts into a *global* registry keyed by name. This module
wraps that with idempotent registration so the same font name is never
registered twice (important when multiple templates share a font, or when the
process renders many certificates).
"""

from __future__ import annotations

import threading
from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


class FontRegistry:
    """Process-wide, thread-safe idempotent font registry."""

    def __init__(self) -> None:
        self._registered: set[str] = set()
        self._lock = threading.Lock()

    def register(self, name: str, path: Path) -> None:
        """Register a TTF under ``name`` if not already registered."""
        with self._lock:
            if name in self._registered:
                return
            if not path.exists():
                raise FileNotFoundError(f"Font file not found: {path}")
            pdfmetrics.registerFont(TTFont(name, str(path)))
            self._registered.add(name)

    def is_registered(self, name: str) -> bool:
        return name in self._registered


# Single shared instance for the whole process.
font_registry = FontRegistry()
