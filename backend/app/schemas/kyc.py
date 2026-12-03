"""KYC, document and photograph schemas.

Private storage references are deliberately absent: the browser accesses files
only through authenticated endpoints that identify records by UUID.
"""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.services.face_matching_service import FaceMatchStatus


class ConsentRequest(BaseModel):
    consent_type: str = Field(pattern="^(photo_capture|face_comparison)$")
    confirmed: bool = Field(default=False)


class ConsentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    customer_id: str
    consent_type: str
    consent_text: dict
    consented_at: datetime
    withdrawn_at: datetime | None


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    customer_id: str
    document_type: str
    document_number_masked: str | None
    front_mime: str
    back_mime: str | None
    is_active: bool
    uploaded_at: datetime


class PhotoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    customer_id: str
    mime_type: str
    captured_at: datetime
    uploaded_at: datetime
    is_active: bool


class KycOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    customer_id: str
    document_id: str | None
    photo_id: str | None
    status: str
    face_match_status: str
    face_match_score: Decimal | None
    face_match_provider: str | None
    face_match_details: dict | None
    decision_by: str | None
    decision_at: datetime | None
    decision_reason: str | None
    attempt_number: int
    created_at: datetime
    updated_at: datetime


class KycSubmitRequest(BaseModel):
    document_id: str
    photo_id: str


class KycDecisionRequest(BaseModel):
    decision: str = Field(
        pattern="^(approve|reject|request_information|request_new_photo|request_corrected_document)$"
    )
    reason: str | None = Field(default=None, max_length=500)


class FaceMatchOut(BaseModel):
    status: FaceMatchStatus
    score: Decimal | None
    provider: str
    details: dict[str, str]


class KycAttemptList(BaseModel):
    items: list[KycOut]
    total: int
