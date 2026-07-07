"""API request/response schemas.

These define the HTTP contract with the Next.js app. They are intentionally
decoupled from the internal ``CertificateRecord`` domain model and from the
renderer's ``Template`` layout model.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class Delivery(str, Enum):
    """How the caller wants the generated PDF returned."""

    INLINE = "inline"   # base64-encoded PDF embedded in the JSON response
    URL = "url"         # persisted to storage; a download URL is returned


class CertificateData(BaseModel):
    """Known, first-class certificate fields.

    Only ``student_name`` and ``course`` are required. Everything else is
    optional; templates decide which fields they actually render. Arbitrary
    extra fields flow through ``GenerateRequest.custom_vars``.
    """

    model_config = ConfigDict(extra="forbid")

    student_name: str = Field(min_length=1)
    course: str = Field(min_length=1)
    university: str | None = None
    collaborator: str | None = None
    organization: str | None = None
    issue_date: str | None = None
    date_range: str | None = None


class GenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    template: str | None = Field(
        default=None, description="Template name; defaults to server setting."
    )
    delivery: Delivery = Delivery.INLINE
    data: CertificateData
    custom_vars: dict[str, str] = Field(
        default_factory=dict,
        description="Arbitrary extra {placeholders} available to the template.",
    )
    certificate_id: str | None = Field(
        default=None,
        description="Optional caller-supplied id (for idempotency/migration).",
    )
    custom_background_base64: str | None = Field(
        default=None,
        description="Optional base64-encoded custom background image (PNG/JPG) to override template background.",
    )


class GenerateResponse(BaseModel):
    certificate_id: str
    template: str
    delivery: Delivery
    verification_url: str
    issued_at: datetime
    pdf_base64: str | None = None
    download_url: str | None = None
    filename: str


class BulkItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    data: CertificateData
    custom_vars: dict[str, str] = Field(default_factory=dict)
    certificate_id: str | None = None
    custom_background_base64: str | None = Field(
        default=None,
        description="Optional base64-encoded custom background image (PNG/JPG) for this specific item.",
    )


class BulkGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    template: str | None = None
    delivery: Delivery = Delivery.URL
    zip: bool = Field(default=True, description="Bundle all PDFs into one ZIP.")
    records: list[BulkItem] = Field(min_length=1)


class BulkItemResult(BaseModel):
    certificate_id: str
    student_name: str
    course: str
    verification_url: str
    filename: str
    # Populated only when zip is False and delivery is inline/url per-item.
    pdf_base64: str | None = None
    download_url: str | None = None
    error: str | None = None


class BulkGenerateResponse(BaseModel):
    template: str
    delivery: Delivery
    count: int
    zipped: bool
    items: list[BulkItemResult]
    # Populated when zip is True.
    zip_base64: str | None = None
    zip_download_url: str | None = None


class VerifyResponse(BaseModel):
    valid: bool
    certificate_id: str
    record: dict[str, Any] | None = None
