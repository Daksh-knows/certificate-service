"""Storage backend tests (inline + local)."""

from __future__ import annotations

from app.storage.inline import InlineStorage
from app.storage.local import LocalStorage


def test_inline_storage_returns_bytes():
    result = InlineStorage().save("k.pdf", b"%PDF-data", "application/pdf")
    assert result.data == b"%PDF-data"
    assert result.url is None


def test_local_storage_writes_file(tmp_path):
    storage = LocalStorage(tmp_path)
    result = storage.save("sub/k.pdf", b"%PDF-data", "application/pdf")
    assert result.url is not None
    written = (tmp_path / "sub" / "k.pdf").read_bytes()
    assert written == b"%PDF-data"
