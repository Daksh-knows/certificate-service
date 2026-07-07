"""Certificate orchestration.

This is the only place that knows the *sequence* of steps for issuing a
certificate: build the render context, render the PDF, persist verification
metadata, and hand the bytes to storage. It depends on abstractions
(renderer, storage backend, verification repository) and never touches
ReportLab, GCS or Firestore directly.
"""

from __future__ import annotations

import base64

from app.config.settings import Settings
from app.models.certificate import CertificateRecord
from app.renderer.engine import PDFRenderer
from app.renderer.template_loader import (
    TemplateConfigError,
    TemplateLoader,
    TemplateNotFoundError,
)
from app.schemas.certificate import (
    CertificateData,
    Delivery,
    GenerateRequest,
    GenerateResponse,
)
from app.storage.base import StorageBackend
from app.utils.ids import generate_certificate_id
from app.utils.text import safe_filename
from app.verification.base import VerificationRepository

CONTENT_TYPE_PDF = "application/pdf"


class TemplateError(ValueError):
    """Raised when a requested template is missing or invalid."""


class RenderedCertificate:
    """Internal carrier for a rendered certificate (used by bulk too)."""

    def __init__(self, record: CertificateRecord, pdf: bytes, filename: str) -> None:
        self.record = record
        self.pdf = pdf
        self.filename = filename


class CertificateService:
    def __init__(
        self,
        renderer: PDFRenderer,
        template_loader: TemplateLoader,
        storage: StorageBackend,
        verification: VerificationRepository,
        settings: Settings,
    ) -> None:
        self._renderer = renderer
        self._templates = template_loader
        self._storage = storage
        self._verification = verification
        self._settings = settings

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #
    def generate(self, request: GenerateRequest) -> GenerateResponse:
        rendered = self.render_and_record(
            data=request.data,
            custom_vars=request.custom_vars,
            template_name=request.template,
            certificate_id=request.certificate_id,
            custom_background_base64=request.custom_background_base64,
        )

        response = GenerateResponse(
            certificate_id=rendered.record.certificate_id,
            template=rendered.record.template,
            delivery=request.delivery,
            verification_url=rendered.record.verification_url,
            issued_at=rendered.record.issued_at,
            filename=rendered.filename,
        )

        if request.delivery is Delivery.INLINE:
            response.pdf_base64 = base64.b64encode(rendered.pdf).decode("ascii")
        else:  # Delivery.URL
            key = f"{rendered.record.certificate_id}/{rendered.filename}"
            result = self._storage.save(key, rendered.pdf, CONTENT_TYPE_PDF)
            response.download_url = result.url
            # If the backend is inline-style (returns bytes), fall back to b64.
            if result.url is None and result.data is not None:
                response.pdf_base64 = base64.b64encode(result.data).decode("ascii")
        return response

    def render_existing(self, record: CertificateRecord) -> tuple[bytes, str]:
        """Re-render an existing certificate from its stored record."""
        loaded = self._load_template(record.template)
        pdf = self._renderer.render(loaded.config, loaded.background, record.fields)
        filename = f"Certificate_{safe_filename(record.student_name)}.pdf"
        return pdf, filename

    def render_and_record(
        self,
        data: CertificateData,
        custom_vars: dict[str, str],
        template_name: str | None,
        certificate_id: str | None,
        custom_background_base64: str | None = None,
    ) -> RenderedCertificate:
        """Render one certificate and persist its verification record.

        Shared by single and bulk flows. Returns the raw bytes so the caller
        decides how to deliver them.
        """
        name = template_name or self._settings.default_template
        loaded = self._load_template(name)

        cert_id = certificate_id or generate_certificate_id()
        verification_url = f"{self._settings.verify_base_url}{cert_id}"

        context = self._build_context(data, custom_vars, cert_id, verification_url)

        # Set custom background if supplied
        background = loaded.background
        if custom_background_base64:
            try:
                background = base64.b64decode(custom_background_base64)
            except Exception as exc:
                raise TemplateError(f"Invalid base64 in custom background: {exc}") from exc

        pdf = self._renderer.render(loaded.config, background, context)

        record = CertificateRecord(
            certificate_id=cert_id,
            template=name,
            student_name=data.student_name,
            course=data.course,
            fields=context,
            verification_url=verification_url,
        )
        self._verification.save(record)

        filename = f"Certificate_{safe_filename(data.student_name)}.pdf"
        return RenderedCertificate(record=record, pdf=pdf, filename=filename)

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #
    def _load_template(self, name: str):
        try:
            return self._templates.load(name)
        except (TemplateNotFoundError, TemplateConfigError) as exc:
            raise TemplateError(str(exc)) from exc

    @staticmethod
    def _build_context(
        data: CertificateData,
        custom_vars: dict[str, str],
        certificate_id: str,
        verification_url: str,
    ) -> dict[str, str]:
        """Merge known fields + custom vars into the render context.

        ``None`` values become empty strings so optional placeholders render
        cleanly. Custom vars are applied last and may override or extend the
        standard set (enabling fully custom template wording).
        """
        context: dict[str, str] = {}
        for key, value in data.model_dump().items():
            context[key] = "" if value is None else str(value)
        context["certificate_id"] = certificate_id
        context["verification_url"] = verification_url
        for key, value in custom_vars.items():
            context[key] = "" if value is None else str(value)
        return context
