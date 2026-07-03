"""Certificate verification endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_verification_repository, require_api_key
from app.schemas.certificate import VerifyResponse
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
