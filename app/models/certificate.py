"""Domain model for a certificate record.

This is the internal representation persisted for verification. It is
deliberately separate from the API schemas (``app.schemas``): the wire format
can evolve independently of what we store.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CertificateRecord(BaseModel):
    """A verifiable certificate record."""

    certificate_id: str
    template: str
    student_name: str
    course: str
    # All resolved template variables (standard + custom) captured for audit
    # and re-rendering, so verification can show exactly what was issued.
    fields: dict[str, Any] = Field(default_factory=dict)
    verification_url: str
    issued_at: datetime = Field(default_factory=_utcnow)

    def to_storage(self) -> dict[str, Any]:
        """Serialisable dict for persistence layers."""
        data = self.model_dump()
        data["issued_at"] = self.issued_at.isoformat()
        return data

    @classmethod
    def from_storage(cls, data: dict[str, Any]) -> "CertificateRecord":
        return cls.model_validate(data)
