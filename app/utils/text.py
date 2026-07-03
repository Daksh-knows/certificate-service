"""Small text helpers."""

from __future__ import annotations


def safe_filename(text: str) -> str:
    """Filesystem-safe slug (matches the original script's behaviour)."""
    cleaned = "".join(
        ch if ch.isalnum() or ch in " _-" else "_" for ch in text
    )
    return cleaned.strip().replace(" ", "_") or "certificate"
