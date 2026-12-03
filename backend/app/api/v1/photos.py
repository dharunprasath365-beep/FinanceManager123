"""Live photograph upload and authenticated preview endpoints."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_current_admin
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import ApiError
from app.models.admin import Admin
from app.schemas.kyc import PhotoOut
from app.services import audit_service, kyc_service
from app.utils.validators import PHOTO_MIMES, validate_upload

router = APIRouter(prefix="/customers", tags=["kyc-photos"])
settings = get_settings()
MAX_BYTES = settings.max_upload_mb * 1024 * 1024


def _parse_captured_at(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ApiError(422, "invalid_timestamp", "Invalid capture timestamp") from exc
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


@router.post("/{customer_id}/photos", response_model=PhotoOut, status_code=201)
async def upload_photo(
    customer_id: str,
    captured_at: Annotated[str, Form(min_length=10, max_length=40)],
    photo: Annotated[UploadFile, File()],
    request: Request,
    consent_id: Annotated[str | None, Form(max_length=36)] = None,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> PhotoOut:
    content = await photo.read(MAX_BYTES + 1)
    mime = validate_upload(
        content=content,
        declared_content_type=photo.content_type or "application/octet-stream",
        allowed=PHOTO_MIMES,
        max_bytes=MAX_BYTES,
    )
    record = kyc_service.upload_photo(
        db,
        customer_id,
        content=content,
        mime=mime,
        captured_at=_parse_captured_at(captured_at),
        consent_id=consent_id,
    )
    audit_service.record(
        db,
        "kyc.photo_uploaded",
        admin_id=admin.id,
        entity_type="customer_photo",
        entity_id=record.id,
        ip_address=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        created_at=datetime.now(UTC),
    )
    db.commit()
    return PhotoOut.model_validate(record)


@router.get("/{customer_id}/photos", response_model=list[PhotoOut])
def list_photos(
    customer_id: str,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> list[PhotoOut]:
    return [PhotoOut.model_validate(p) for p in kyc_service.list_photos(db, customer_id)]


@router.get("/{customer_id}/photos/{photo_id}/content")
def photo_content(
    customer_id: str,
    photo_id: str,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> Response:
    content, mime = kyc_service.photo_content(db, photo_id, customer_id)
    return Response(
        content=content,
        media_type=mime,
        headers={
            "Content-Disposition": f'inline; filename="{photo_id}"',
            "Cache-Control": "no-store, private",
            "X-Content-Type-Options": "nosniff",
        },
    )
