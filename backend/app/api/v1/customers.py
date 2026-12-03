"""Customer REST endpoints (administrator only)."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_current_admin
from app.core.database import get_db
from app.models.admin import Admin
from app.schemas.customer import (
    CustomerCreate,
    CustomerList,
    CustomerOut,
    CustomerSummary,
    CustomerUpdate,
)
from app.schemas.group import GroupOut
from app.services import audit_service, customer_service, group_service

router = APIRouter(prefix="/customers", tags=["customers"])


def _audit(session: Session, admin: Admin, action: str, customer_id: str, request: Request) -> None:
    audit_service.record(
        session,
        action,
        admin_id=admin.id,
        entity_type="customer",
        entity_id=customer_id,
        ip_address=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        created_at=datetime.now(UTC),
    )
    session.commit()


@router.post("", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
def create_customer(
    payload: CustomerCreate,
    request: Request,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> CustomerOut:
    customer = customer_service.create_customer(db, payload, admin.id)
    _audit(db, admin, "customer.created", customer.id, request)
    return CustomerOut.model_validate(customer)


@router.get("", response_model=CustomerList)
def list_customers(
    search: str | None = Query(default=None, max_length=100),
    customer_status: str | None = Query(default=None, alias="status"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=25, ge=1, le=200),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> CustomerList:
    rows, total = customer_service.list_customers(
        db, search=search, status=customer_status, skip=skip, limit=limit
    )
    return CustomerList(
        items=[CustomerOut.model_validate(row) for row in rows],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{customer_id}", response_model=CustomerOut)
def get_customer(
    customer_id: str,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> CustomerOut:
    return CustomerOut.model_validate(customer_service.get_customer(db, customer_id))


@router.patch("/{customer_id}", response_model=CustomerOut)
def update_customer(
    customer_id: str,
    payload: CustomerUpdate,
    request: Request,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> CustomerOut:
    customer = customer_service.update_customer(db, customer_id, payload, admin.id)
    _audit(db, admin, "customer.updated", customer.id, request)
    return CustomerOut.model_validate(customer)


@router.post("/{customer_id}/archive", response_model=CustomerOut)
def archive_customer(
    customer_id: str,
    request: Request,
    reason: str | None = Query(default=None, max_length=500),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> CustomerOut:
    customer = customer_service.archive_customer(db, customer_id, admin.id, reason)
    _audit(db, admin, "customer.archived", customer.id, request)
    return CustomerOut.model_validate(customer)


@router.get("/{customer_id}/groups", response_model=list[GroupOut])
def customer_groups(
    customer_id: str,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> list[GroupOut]:
    customer_service.get_customer(db, customer_id)
    return [GroupOut.model_validate(row) for row in group_service.customer_groups(db, customer_id)]


@router.get("/{customer_id}/summary", response_model=CustomerSummary)
def customer_summary(
    customer_id: str,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> CustomerSummary:
    return CustomerSummary.model_validate(customer_service.customer_summary(db, customer_id))
