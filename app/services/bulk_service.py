"""Bulk certificate generation.

Accepts many records, renders each, and optionally bundles them into a ZIP.
The flow is synchronous today but deliberately structured so it can later be
moved to a background worker (Cloud Tasks / Pub-Sub): ``generate`` is a pure
function of its request and its injected dependencies, with no request-scoped
state — an enqueued job could call the exact same method.
"""

from __future__ import annotations

import base64
import io
import zipfile

from app.schemas.certificate import (
    BulkGenerateRequest,
    BulkGenerateResponse,
    BulkItemResult,
    Delivery,
)
from app.services.certificate_service import CONTENT_TYPE_PDF, CertificateService
from app.storage.base import StorageBackend

CONTENT_TYPE_ZIP = "application/zip"


class BulkService:
    def __init__(self, certificates: CertificateService, storage: StorageBackend) -> None:
        self._certificates = certificates
        self._storage = storage

    def generate(self, request: BulkGenerateRequest) -> BulkGenerateResponse:
        rendered = []
        items: list[BulkItemResult] = []

        for item in request.records:
            try:
                rc = self._certificates.render_and_record(
                    data=item.data,
                    custom_vars=item.custom_vars,
                    template_name=request.template,
                    certificate_id=item.certificate_id,
                    custom_background_base64=item.custom_background_base64,
                )
            except Exception as exc:  # noqa: BLE001 - isolate per-record failures
                items.append(BulkItemResult(
                    certificate_id=item.certificate_id or "",
                    student_name=item.data.student_name,
                    course=item.data.course,
                    verification_url="",
                    filename="",
                    error=str(exc),
                ))
                continue

            rendered.append(rc)
            items.append(BulkItemResult(
                certificate_id=rc.record.certificate_id,
                student_name=rc.record.student_name,
                course=rc.record.course,
                verification_url=rc.record.verification_url,
                filename=rc.filename,
            ))

        template_name = rendered[0].record.template if rendered else (
            request.template or ""
        )
        response = BulkGenerateResponse(
            template=template_name,
            delivery=request.delivery,
            count=len(rendered),
            zipped=request.zip,
            items=items,
        )

        if request.zip:
            self._deliver_zip(request, rendered, response)
        else:
            self._deliver_individual(request, rendered, items)
        return response

    # ------------------------------------------------------------------ #
    def _deliver_zip(self, request, rendered, response) -> None:
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            used: dict[str, int] = {}
            for rc in rendered:
                name = self._unique(rc.filename, used)
                zf.writestr(name, rc.pdf)
        zip_bytes = buffer.getvalue()

        if request.delivery is Delivery.INLINE:
            response.zip_base64 = base64.b64encode(zip_bytes).decode("ascii")
        else:
            key = "bulk/certificates.zip"
            result = self._storage.save(key, zip_bytes, CONTENT_TYPE_ZIP)
            response.zip_download_url = result.url
            if result.url is None and result.data is not None:
                response.zip_base64 = base64.b64encode(result.data).decode("ascii")

    def _deliver_individual(self, request, rendered, items) -> None:
        by_id = {rc.record.certificate_id: rc for rc in rendered}
        for item in items:
            rc = by_id.get(item.certificate_id)
            if rc is None:
                continue
            if request.delivery is Delivery.INLINE:
                item.pdf_base64 = base64.b64encode(rc.pdf).decode("ascii")
            else:
                key = f"{rc.record.certificate_id}/{rc.filename}"
                result = self._storage.save(key, rc.pdf, CONTENT_TYPE_PDF)
                item.download_url = result.url
                if result.url is None and result.data is not None:
                    item.pdf_base64 = base64.b64encode(result.data).decode("ascii")

    @staticmethod
    def _unique(name: str, used: dict[str, int]) -> str:
        """Avoid clobbering duplicate filenames inside the ZIP."""
        if name not in used:
            used[name] = 1
            return name
        used[name] += 1
        stem, _, ext = name.rpartition(".")
        return f"{stem}_{used[name]}.{ext}" if ext else f"{name}_{used[name]}"
