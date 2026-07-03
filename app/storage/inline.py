"""Inline storage: keep the bytes and return them to the caller.

Used when the API caller wants the PDF straight back (base64 or streamed).
No persistence happens.
"""

from __future__ import annotations

from app.storage.base import StorageBackend, StorageResult


class InlineStorage(StorageBackend):
    def save(self, key: str, data: bytes, content_type: str) -> StorageResult:
        return StorageResult(key=key, content_type=content_type, data=data)
