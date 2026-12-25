"""KYC workflow: consents, encrypted documents/photos, matching and decisions."""

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.models.customer import Customer
from app.models.customer_photo import CustomerPhoto
from app.models.identity_document import IdentityDocument
from app.models.kyc import KycConsentRecord, KycVerification
from app.services import face_matching_service as face_matching
from app.services.storage_service import storage
from app.utils.id_generator import new_uuid
from app.utils.validators import mask_identifier

DOCUMENT_TYPES = {"aadhaar", "driving_licence", "voter_id", "passport", "other"}

CONSENT_TEXTS = {
    "photo_capture": (
        "I consent to the capture and secure storage of my photograph for the purpose "
        "of verifying my identity for a loan application."
    ),
    "face_comparison": (
        "I consent to an automated comparison between my identity document photograph "
        "and my live photograph. A similarity score is advisory only and will not by "
        "itself determine approval. I understand I may choose manual verification instead."
    ),
}

DECISION_STATUS = {
    "approve": "verified",
    "reject": "rejected",
    "request_information": "additional_information_required",
    "request_new_photo": "photo_pending",
    "request_corrected_document": "documents_pending",
}


def _customer(session: Session, customer_id: str) -> Customer:
    customer = session.get(Customer, customer_id)
    if customer is None:
        raise ApiError(404, "customer_not_found", "Customer not found")
    return customer


def _document(session: Session, document_id: str, customer_id: str) -> IdentityDocument:
    doc = session.get(IdentityDocument, document_id)
    if doc is None or doc.customer_id != customer_id:
        raise ApiError(404, "document_not_found", "Document not found for this customer")
    return doc


def _photo(session: Session, photo_id: str, customer_id: str) -> CustomerPhoto:
    photo = session.get(CustomerPhoto, photo_id)
    if photo is None or photo.customer_id != customer_id:
        raise ApiError(404, "photo_not_found", "Photograph not found for this customer")
    return photo


def list_consents(session: Session, customer_id: str) -> list[KycConsentRecord]:
    return list(
        session.scalars(
            select(KycConsentRecord)
            .where(KycConsentRecord.customer_id == customer_id)
            .order_by(KycConsentRecord.consented_at.desc())
        ).all()
    )


def current_verification(session: Session, customer_id: str) -> KycVerification | None:
    return session.scalar(
        select(KycVerification)
        .where(KycVerification.customer_id == customer_id)
        .order_by(KycVerification.created_at.desc())
    )


def record_consent(
    session: Session,
    customer_id: str,
    *,
    consent_type: str,
    confirmed: bool,
    ip_address: str | None,
    user_agent: str | None,
) -> KycConsentRecord:
    _customer(session, customer_id)
    if not confirmed:
        raise ApiError(422, "consent_required", "Explicit consent is required")
    record = KycConsentRecord(
        id=new_uuid(),
        customer_id=customer_id,
        consent_type=consent_type,
        consent_text={"en": CONSENT_TEXTS[consent_type], "ta": ""},
        consented_at=datetime.now(UTC),
        ip_address=(ip_address or "")[:64] or None,
    )
    session.add(record)
    session.commit()
    return record


def upload_document(
    session: Session,
    customer_id: str,
    *,
    admin_id: str,
    document_type: str,
    document_number: str | None,
    document_number_last4: str | None,
    front_content: bytes,
    front_mime: str,
    back_content: bytes | None,
    back_mime: str | None,
) -> IdentityDocument:
    _customer(session, customer_id)
    if document_type not in DOCUMENT_TYPES:
        raise ApiError(422, "invalid_document_type", "Unsupported document type")
    if document_type == "aadhaar" and document_number:
        raise ApiError(
            422,
            "full_aadhaar_not_accepted",
            "Enter only the last 4 digits of the Aadhaar number; full numbers are not stored",
        )

    doc_id = new_uuid()
    encrypted_number = None
    masked_number = None
    if document_number:
        from app.core.encryption import encrypt_text

        encrypted_number = encrypt_text(
            document_number, f"customer:{customer_id}:docnumber:{doc_id}"
        )
        masked_number = mask_identifier(document_number)
    elif document_number_last4:
        masked_number = mask_identifier(document_number_last4)

    front_ref = storage.store(front_content, customer_id=customer_id, purpose="document-front")
    back_ref = (
        storage.store(back_content, customer_id=customer_id, purpose="document-back")
        if back_content
        else None
    )
    doc = IdentityDocument(
        id=doc_id,
        customer_id=customer_id,
        document_type=document_type,
        document_number_encrypted=encrypted_number,
        document_number_masked=masked_number,
        front_storage_ref=front_ref,
        back_storage_ref=back_ref,
        front_mime=front_mime,
        back_mime=back_mime,
        is_active=True,
        uploaded_at=datetime.now(UTC),
        uploaded_by=admin_id,
    )
    session.add(doc)
    session.commit()
    return doc


def list_documents(session: Session, customer_id: str) -> list[IdentityDocument]:
    return list(
        session.scalars(
            select(IdentityDocument)
            .where(
                IdentityDocument.customer_id == customer_id, IdentityDocument.is_active.is_(True)
            )
            .order_by(IdentityDocument.uploaded_at.desc())
        ).all()
    )


def document_content(
    session: Session, document_id: str, customer_id: str, side: str
) -> tuple[bytes, str]:
    doc = _document(session, document_id, customer_id)
    if side == "front":
        ref, mime = doc.front_storage_ref, doc.front_mime
    elif side == "back" and doc.back_storage_ref:
        ref, mime = doc.back_storage_ref, doc.back_mime or "application/octet-stream"
    else:
        raise ApiError(404, "document_side_missing", "No file is available for that side")
    return storage.read(ref, customer_id=customer_id, purpose=f"document-{side}"), mime


def upload_photo(
    session: Session,
    customer_id: str,
    *,
    content: bytes,
    mime: str,
    captured_at: datetime,
    consent_id: str | None,
) -> CustomerPhoto:
    _customer(session, customer_id)
    consent = None
    if consent_id:
        consent = session.get(KycConsentRecord, consent_id)
        if (
            consent is None
            or consent.customer_id != customer_id
            or consent.withdrawn_at is not None
        ):
            raise ApiError(403, "consent_invalid", "A valid photo-capture consent is required")
        if consent.consent_type != "photo_capture":
            raise ApiError(403, "consent_invalid", "The supplied consent is not for photo capture")
    else:
        has_consent = session.scalar(
            select(func.count())
            .select_from(KycConsentRecord)
            .where(
                KycConsentRecord.customer_id == customer_id,
                KycConsentRecord.consent_type == "photo_capture",
                KycConsentRecord.withdrawn_at.is_(None),
            )
        )
        if not has_consent:
            raise ApiError(403, "consent_required", "Obtain photo-capture consent before uploading")

    ref = storage.store(content, customer_id=customer_id, purpose="photo")
    photo = CustomerPhoto(
        id=new_uuid(),
        customer_id=customer_id,
        storage_ref=ref,
        mime_type=mime,
        consent_id=consent.id if consent else None,
        captured_at=captured_at,
        uploaded_at=datetime.now(UTC),
        is_active=True,
    )
    session.add(photo)
    session.commit()
    return photo


def list_photos(session: Session, customer_id: str) -> list[CustomerPhoto]:
    return list(
        session.scalars(
            select(CustomerPhoto)
            .where(CustomerPhoto.customer_id == customer_id, CustomerPhoto.is_active.is_(True))
            .order_by(CustomerPhoto.uploaded_at.desc())
        ).all()
    )


def photo_content(session: Session, photo_id: str, customer_id: str) -> tuple[bytes, str]:
    photo = _photo(session, photo_id, customer_id)
    return storage.read(
        photo.storage_ref, customer_id=customer_id, purpose="photo"
    ), photo.mime_type


def submit_for_review(
    session: Session, customer_id: str, *, document_id: str, photo_id: str
) -> KycVerification:
    _customer(session, customer_id)
    doc = _document(session, document_id, customer_id)
    photo = _photo(session, photo_id, customer_id)
    previous = current_verification(session, customer_id)
    attempt = (previous.attempt_number + 1) if previous else 1
    now = datetime.now(UTC)
    verification = KycVerification(
        id=new_uuid(),
        customer_id=customer_id,
        document_id=doc.id,
        photo_id=photo.id,
        status="processing",
        face_match_status=face_matching.FaceMatchStatus.NOT_RUN.value,
        attempt_number=attempt,
        created_at=now,
        updated_at=now,
    )
    session.add(verification)
    session.commit()
    return verification


def list_attempts(session: Session, customer_id: str) -> list[KycVerification]:
    return list(
        session.scalars(
            select(KycVerification)
            .where(KycVerification.customer_id == customer_id)
            .order_by(KycVerification.created_at.desc())
        ).all()
    )


def get_verification(session: Session, verification_id: str) -> KycVerification:
    verification = session.get(KycVerification, verification_id)
    if verification is None:
        raise ApiError(404, "verification_not_found", "Verification attempt not found")
    return verification


def run_face_match(session: Session, verification_id: str) -> KycVerification:
    verification = get_verification(session, verification_id)
    if verification.document_id is None or verification.photo_id is None:
        raise ApiError(422, "kyc_incomplete", "A document and a photograph are required")
    face_consent = session.scalar(
        select(KycConsentRecord.id)
        .where(
            KycConsentRecord.customer_id == verification.customer_id,
            KycConsentRecord.consent_type == "face_comparison",
            KycConsentRecord.withdrawn_at.is_(None),
        )
        .limit(1)
    )
    if face_consent is None:
        raise ApiError(
            403, "consent_required", "Obtain face-comparison consent before running comparison"
        )
    document_bytes, _ = document_content(
        session, verification.document_id, verification.customer_id, "front"
    )
    photo_bytes, _ = photo_content(session, verification.photo_id, verification.customer_id)
    result = face_matching.get_provider().compare(document_bytes, photo_bytes)

    verification.face_match_status = result.status.value
    verification.face_match_score = result.score
    verification.face_match_provider = result.provider
    verification.face_match_details = result.details
    # Automated output never finalises KYC; it always routes to a human reviewer.
    verification.status = "manual_review_required"
    verification.updated_at = datetime.now(UTC)
    session.add(verification)
    session.commit()
    return verification


def decide(
    session: Session,
    verification_id: str,
    *,
    decision: str,
    reason: str | None,
    admin_id: str,
) -> KycVerification:
    verification = get_verification(session, verification_id)
    if decision not in DECISION_STATUS:
        raise ApiError(422, "invalid_decision", "Unsupported KYC decision")
    if decision in {
        "reject",
        "request_information",
        "request_new_photo",
        "request_corrected_document",
    }:
        if not reason or len(reason.strip()) < 3:
            raise ApiError(422, "reason_required", "A reason is required for this decision")
    verification.status = DECISION_STATUS[decision]
    verification.decision_by = admin_id
    verification.decision_by_actor_id = admin_id
    verification.decision_at = datetime.now(UTC)
    verification.decision_reason = reason.strip() if reason else None
    verification.updated_at = verification.decision_at
    session.add(verification)
    session.commit()
    return verification
