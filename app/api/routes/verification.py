"""Certificate verification endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.api.deps import (
    get_certificate_service,
    get_verification_repository,
    require_api_key,
)
from app.schemas.certificate import VerifyResponse
from app.services.certificate_service import CertificateService, TemplateError
from app.verification.base import VerificationRepository

router = APIRouter(tags=["verification"], dependencies=[Depends(require_api_key)])


@router.get("/verify/{certificate_id}", response_model=VerifyResponse)
def verify(
    certificate_id: str,
    repository: VerificationRepository = Depends(get_verification_repository),
) -> VerifyResponse:
    record = repository.get(certificate_id)
    if record is None:
        return VerifyResponse(valid=False, certificate_id=certificate_id, record=None)
    return VerifyResponse(
        valid=True,
        certificate_id=certificate_id,
        record=record.to_storage(),
    )


@router.get("/download/{certificate_id}")
def download(
    certificate_id: str,
    repository: VerificationRepository = Depends(get_verification_repository),
    cert_service: CertificateService = Depends(get_certificate_service),
) -> Response:
    record = repository.get(certificate_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Certificate not found.",
        )

    try:
        pdf_bytes, filename = cert_service.render_existing(record)
    except TemplateError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Template error during rendering: {exc}",
        )

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        },
    )


@router.delete("/delete/{certificate_id}")
def delete_certificate(
    certificate_id: str,
    repository: VerificationRepository = Depends(get_verification_repository),
) -> dict[str, str | bool]:
    deleted = repository.delete(certificate_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Certificate not found.",
        )
    return {"success": True, "message": "Certificate deleted successfully."}
