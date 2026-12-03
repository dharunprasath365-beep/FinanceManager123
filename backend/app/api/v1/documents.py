"""Encrypted identity document upload and authenticated preview endpoints."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_current_admin
from app.core.config import get_settings
from app.core.database import get_db
from app.models.admin import Admin
from app.schemas.kyc import DocumentOut
from app.services import audit_service, kyc_service
from app.utils.validators import DOCUMENT_MIMES, validate_upload

router = APIRouter(prefix="/customers", tags=["kyc-documents"])
settings = get_settings()
MAX_BYTES = settings.max_upload_mb * 1024 * 1024


def _secure_file_response(content: bytes, mime: str, filename: str) -> Response:
    return Response(
        content=content,
        media_type=mime,
        headers={
            "Content-Disposition": f'inline; filename="{filename}"',
            "Cache-Control": "no-store, private",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/{customer_id}/documents", response_model=DocumentOut, status_code=201)
async def upload_document(
    customer_id: str,
    request: Request,
    document_type: Annotated[str, Form(min_length=2, max_length=40)],
    front: Annotated[UploadFile, File()],
    document_number: Annotated[str | None, Form(max_length=64)] = None,
    document_number_last4: Annotated[str | None, Form(pattern=r"^\d{4}$")] = None,
    back: Annotated[UploadFile | None, File()] = None,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> DocumentOut:
    front_content = await front.read(MAX_BYTES + 1)
    front_mime = validate_upload(
        content=front_content,
        declared_content_type=front.content_type or "application/octet-stream",
        allowed=DOCUMENT_MIMES,
        max_bytes=MAX_BYTES,
    )
    back_content = await back.read(MAX_BYTES + 1) if back else None
    back_mime = None
    if back_content:
        back_mime = validate_upload(
            content=back_content,
            declared_content_type=back.content_type or "application/octet-stream",
            allowed=DOCUMENT_MIMES,
            max_bytes=MAX_BYTES,
        )

    document = kyc_service.upload_document(
        db,
        customer_id,
        admin_id=admin.id,
        document_type=document_type,
        document_number=document_number,
        document_number_last4=document_number_last4,
        front_content=front_content,
        front_mime=front_mime,
        back_content=back_content,
        back_mime=back_mime,
    )
    audit_service.record(
        db,
        "kyc.document_uploaded",
        admin_id=admin.id,
        entity_type="identity_document",
        entity_id=document.id,
        ip_address=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        created_at=datetime.now(UTC),
    )
    db.commit()
    return DocumentOut.model_validate(document)


@router.get("/{customer_id}/documents", response_model=list[DocumentOut])
def list_documents(
    customer_id: str,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> list[DocumentOut]:
    return [DocumentOut.model_validate(doc) for doc in kyc_service.list_documents(db, customer_id)]


@router.get("/{customer_id}/documents/{document_id}/content")
def document_content(
    customer_id: str,
    document_id: str,
    side: str = Query(default="front", pattern="^(front|back)$"),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> Response:
    content, mime = kyc_service.document_content(db, document_id, customer_id, side)
    return _secure_file_response(content, mime, f"{document_id}-{side}")
