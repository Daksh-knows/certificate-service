"""Certificate generation endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_bulk_service, get_certificate_service, require_api_key
from app.config.settings import get_settings
from app.schemas.certificate import (
    BulkGenerateRequest,
    BulkGenerateResponse,
    GenerateRequest,
    GenerateResponse,
)
from app.services.bulk_service import BulkService
from app.services.certificate_service import CertificateService, TemplateError

router = APIRouter(
    prefix="/generate",
    tags=["certificates"],
    dependencies=[Depends(require_api_key)],
)


@router.post("", response_model=GenerateResponse)
def generate(
    request: GenerateRequest,
    service: CertificateService = Depends(get_certificate_service),
) -> GenerateResponse:
    try:
        return service.generate(request)
    except TemplateError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/bulk", response_model=BulkGenerateResponse)
def generate_bulk(
    request: BulkGenerateRequest,
    service: BulkService = Depends(get_bulk_service),
) -> BulkGenerateResponse:
    max_records = get_settings().max_bulk_records
    if len(request.records) > max_records:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Too many records: {len(request.records)} > {max_records}.",
        )
    return service.generate(request)
