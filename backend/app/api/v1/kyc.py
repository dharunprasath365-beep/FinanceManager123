"""KYC workflow REST endpoints."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_current_admin
from app.core.database import get_db
from app.models.admin import Admin
from app.schemas.kyc import (
    ConsentOut,
    ConsentRequest,
    FaceMatchOut,
    KycAttemptList,
    KycDecisionRequest,
    KycOut,
    KycSubmitRequest,
)
from app.services import audit_service, kyc_service

router = APIRouter(tags=["kyc"])


def _audit(session: Session, admin: Admin, action: str, entity_id: str, request: Request) -> None:
    audit_service.record(
        session,
        action,
        admin_id=admin.id,
        entity_type="kyc_verification",
        entity_id=entity_id,
        ip_address=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        created_at=datetime.now(UTC),
    )
    session.commit()


@router.post("/customers/{customer_id}/kyc/consent", response_model=ConsentOut, status_code=201)
def record_consent(
    customer_id: str,
    payload: ConsentRequest,
    request: Request,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ConsentOut:
    record = kyc_service.record_consent(
        db,
        customer_id,
        consent_type=payload.consent_type,
        confirmed=payload.confirmed,
        ip_address=client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    audit_service.record(
        db,
        "kyc.consent_recorded",
        admin_id=admin.id,
        entity_type="kyc_consent",
        entity_id=record.id,
        created_at=datetime.now(UTC),
    )
    db.commit()
    return ConsentOut.model_validate(record)


@router.get("/customers/{customer_id}/kyc/consents", response_model=list[ConsentOut])
def list_consents(
    customer_id: str,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> list[ConsentOut]:
    return [ConsentOut.model_validate(row) for row in kyc_service.list_consents(db, customer_id)]


@router.get("/customers/{customer_id}/kyc", response_model=KycOut | None)
def current_kyc(
    customer_id: str,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> KycOut | None:
    verification = kyc_service.current_verification(db, customer_id)
    return KycOut.model_validate(verification) if verification else None


@router.get("/customers/{customer_id}/kyc/attempts", response_model=KycAttemptList)
def kyc_attempts(
    customer_id: str,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> KycAttemptList:
    rows = kyc_service.list_attempts(db, customer_id)
    return KycAttemptList(
        items=[KycOut.model_validate(row) for row in rows],
        total=len(rows),
    )


@router.post("/customers/{customer_id}/kyc/submit", response_model=KycOut, status_code=201)
def submit_kyc(
    customer_id: str,
    payload: KycSubmitRequest,
    request: Request,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> KycOut:
    verification = kyc_service.submit_for_review(
        db, customer_id, document_id=payload.document_id, photo_id=payload.photo_id
    )
    _audit(db, admin, "kyc.submitted", verification.id, request)
    return KycOut.model_validate(verification)


@router.post("/kyc/{verification_id}/match", response_model=FaceMatchOut)
def run_face_match(
    verification_id: str,
    request: Request,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> FaceMatchOut:
    verification = kyc_service.run_face_match(db, verification_id)
    _audit(db, admin, "kyc.face_match_run", verification.id, request)
    return FaceMatchOut(
        status=verification.face_match_status,
        score=verification.face_match_score,
        provider=verification.face_match_provider or "unknown",
        details=verification.face_match_details or {},
    )


@router.post("/kyc/{verification_id}/decision", response_model=KycOut)
def decide_kyc(
    verification_id: str,
    payload: KycDecisionRequest,
    request: Request,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> KycOut:
    verification = kyc_service.decide(
        db,
        verification_id,
        decision=payload.decision,
        reason=payload.reason,
        admin_id=admin.id,
    )
    _audit(db, admin, "kyc.decision", verification.id, request)
    return KycOut.model_validate(verification)
