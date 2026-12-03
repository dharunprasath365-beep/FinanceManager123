"""Group REST endpoints."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_current_admin
from app.core.database import get_db
from app.models.admin import Admin
from app.schemas.customer import CustomerOut
from app.schemas.group import (
    GroupCreate,
    GroupList,
    GroupOut,
    GroupSummary,
    GroupUpdate,
    MemberAdd,
    MemberList,
    MemberOut,
)
from app.services import audit_service, group_service

router = APIRouter(prefix="/groups", tags=["groups"])


def _audit(session: Session, admin: Admin, action: str, entity_id: str, request: Request) -> None:
    audit_service.record(
        session,
        action,
        admin_id=admin.id,
        entity_type="group",
        entity_id=entity_id,
        ip_address=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        created_at=datetime.now(UTC),
    )
    session.commit()


@router.post("", response_model=GroupOut, status_code=201)
def create_group(
    payload: GroupCreate,
    request: Request,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> GroupOut:
    group = group_service.create_group(db, payload)
    _audit(db, admin, "group.created", group.id, request)
    return GroupOut.model_validate(group)


@router.get("", response_model=GroupList)
def list_groups(
    search: str | None = Query(default=None, max_length=100),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=25, ge=1, le=200),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> GroupList:
    rows, total = group_service.list_groups(db, search=search, skip=skip, limit=limit)
    return GroupList(items=[GroupOut.model_validate(row) for row in rows], total=total)


@router.get("/{group_id}", response_model=GroupOut)
def get_group(
    group_id: str,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> GroupOut:
    return GroupOut.model_validate(group_service.get_group(db, group_id))


@router.patch("/{group_id}", response_model=GroupOut)
def update_group(
    group_id: str,
    payload: GroupUpdate,
    request: Request,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> GroupOut:
    group = group_service.update_group(db, group_id, payload)
    _audit(db, admin, "group.updated", group.id, request)
    return GroupOut.model_validate(group)


@router.post("/{group_id}/members", response_model=MemberOut, status_code=201)
def add_member(
    group_id: str,
    payload: MemberAdd,
    request: Request,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MemberOut:
    member = group_service.add_member(db, group_id, payload.customer_id, payload.notes)
    _audit(db, admin, "group.member_added", group_id, request)
    return MemberOut.model_validate(member)


@router.get("/{group_id}/members", response_model=MemberList)
def list_members(
    group_id: str,
    active_only: bool = Query(default=True),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MemberList:
    rows, customers = group_service.list_members(db, group_id, active_only=active_only)
    return MemberList(
        items=[MemberOut.model_validate(row) for row in rows],
        total=len(rows),
        customers={key: CustomerOut.model_validate(value) for key, value in customers.items()},
    )


@router.post("/{group_id}/members/{customer_id}/remove", response_model=MemberOut)
def remove_member(
    group_id: str,
    customer_id: str,
    request: Request,
    notes: str | None = Query(default=None, max_length=500),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MemberOut:
    member = group_service.remove_member(db, group_id, customer_id, notes)
    _audit(db, admin, "group.member_removed", group_id, request)
    return MemberOut.model_validate(member)


@router.get("/{group_id}/summary", response_model=GroupSummary)
def group_summary(
    group_id: str,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> GroupSummary:
    return GroupSummary.model_validate(group_service.summary(db, group_id))
