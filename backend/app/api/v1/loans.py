"""Loan REST endpoints."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_current_admin
from app.core.database import get_db
from app.models.admin import Admin
from app.schemas.loan import LoanCreate, LoanInstallmentOut, LoanList, LoanOut, LoanScheduleOut
from app.services import audit_service, loan_service

router = APIRouter(prefix="/loans", tags=["loans"])


@router.post("", response_model=LoanOut, status_code=201)
def create_loan(
    payload: LoanCreate,
    request: Request,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> LoanOut:
    loan = loan_service.create_loan(db, payload)
    audit_service.record(
        db,
        "loan.created",
        admin_id=admin.id,
        entity_type="loan",
        entity_id=loan.id,
        details={
            "loan_id": loan.loan_id,
            "customer_id": loan.customer_id,
            "scheme_id": loan.scheme_id,
            "principal_amount": format(loan.principal_amount, ".2f"),
            "total_payable": format(loan.total_payable, ".2f"),
        },
        ip_address=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        created_at=datetime.now(UTC),
    )
    db.commit()
    return LoanOut.model_validate(loan)


@router.get("", response_model=LoanList)
def list_loans(
    search: str | None = Query(default=None, max_length=100),
    customer_id: str | None = Query(default=None),
    group_id: str | None = Query(default=None),
    scheme_id: str | None = Query(default=None),
    status: str | None = Query(default=None, max_length=20),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=25, ge=1, le=200),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> LoanList:
    rows, total = loan_service.list_loans(
        db,
        search=search,
        skip=skip,
        limit=limit,
        customer_id=customer_id,
        group_id=group_id,
        scheme_id=scheme_id,
        status=status,
    )
    return LoanList(
        items=[LoanOut.model_validate(row) for row in rows], total=total, skip=skip, limit=limit
    )


@router.get("/{loan_id}", response_model=LoanOut)
def get_loan(
    loan_id: str,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> LoanOut:
    return LoanOut.model_validate(loan_service.get_loan(db, loan_id))


@router.get("/{loan_id}/schedule", response_model=LoanScheduleOut)
def get_schedule(
    loan_id: str,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> LoanScheduleOut:
    loan = loan_service.get_loan(db, loan_id)
    rows = loan_service.schedule(db, loan_id)
    return LoanScheduleOut(
        loan_id=loan.loan_id,
        duration_weeks=loan.duration_weeks,
        total_payable=format(loan.total_payable, ".2f"),
        installments=[LoanInstallmentOut.model_validate(row) for row in rows],
    )
