"""In-memory verification store for local dev and tests."""

from __future__ import annotations

import threading

from app.models.certificate import CertificateRecord
from app.verification.base import VerificationRepository


class InMemoryRepository(VerificationRepository):
    def __init__(self) -> None:
        self._store: dict[str, CertificateRecord] = {}
        self._lock = threading.Lock()

    def save(self, record: CertificateRecord) -> None:
        with self._lock:
            self._store[record.certificate_id] = record

    def get(self, certificate_id: str) -> CertificateRecord | None:
        with self._lock:
            return self._store.get(certificate_id)
