"""Local filesystem storage (development / self-hosted)."""

from __future__ import annotations

from pathlib import Path

from app.storage.base import StorageBackend, StorageResult


class LocalStorage(StorageBackend):
    def __init__(self, directory: Path) -> None:
        self._dir = Path(directory)
        self._dir.mkdir(parents=True, exist_ok=True)

    def save(self, key: str, data: bytes, content_type: str) -> StorageResult:
        # ``key`` may contain subdirectories (e.g. "certificates/AB12.pdf").
        target = self._dir / key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return StorageResult(
            key=key,
            content_type=content_type,
            url=target.resolve().as_uri(),
        )
