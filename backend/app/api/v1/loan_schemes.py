"""Loan scheme REST endpoints."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_current_admin
from app.core.database import get_db
from app.models.admin import Admin
from app.schemas.loan import LoanSchemeCreate, LoanSchemeList, LoanSchemeOut, LoanSchemeUpdate
from app.services import audit_service, loan_scheme_service

router = APIRouter(prefix="/loan-schemes", tags=["loan-schemes"])


def _audit(session: Session, admin: Admin, action: str, entity_id: str, request: Request) -> None:
    audit_service.record(
        session,
        action,
        admin_id=admin.id,
        entity_type="loan_scheme",
        entity_id=entity_id,
        ip_address=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        created_at=datetime.now(UTC),
    )
    session.commit()


@router.post("", response_model=LoanSchemeOut, status_code=201)
def create_scheme(
    payload: LoanSchemeCreate,
    request: Request,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> LoanSchemeOut:
    scheme = loan_scheme_service.create_scheme(db, payload)
    _audit(db, admin, "loan_scheme.created", scheme.id, request)
    return LoanSchemeOut.model_validate(scheme)


@router.get("", response_model=LoanSchemeList)
def list_schemes(
    search: str | None = Query(default=None, max_length=100),
    status: str | None = Query(default=None, pattern="^(active|inactive)$"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> LoanSchemeList:
    rows, total = loan_scheme_service.list_schemes(
        db, search=search, skip=skip, limit=limit, status=status
    )
    return LoanSchemeList(items=[LoanSchemeOut.model_validate(row) for row in rows], total=total)


@router.get("/{scheme_id}", response_model=LoanSchemeOut)
def get_scheme(
    scheme_id: str,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> LoanSchemeOut:
    return LoanSchemeOut.model_validate(loan_scheme_service.get_scheme(db, scheme_id))


@router.patch("/{scheme_id}", response_model=LoanSchemeOut)
def update_scheme(
    scheme_id: str,
    payload: LoanSchemeUpdate,
    request: Request,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> LoanSchemeOut:
    scheme = loan_scheme_service.update_scheme(db, scheme_id, payload)
    _audit(db, admin, "loan_scheme.updated", scheme.id, request)
    return LoanSchemeOut.model_validate(scheme)
