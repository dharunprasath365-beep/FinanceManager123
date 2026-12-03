"""Group creation, membership lifecycle and capacity enforcement."""

from datetime import UTC, datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.models.customer import Customer
from app.models.group import FinanceGroup, GroupMember
from app.services import dashboard_service
from app.utils.id_generator import new_uuid, next_business_id


def _group(session: Session, group_id: str) -> FinanceGroup:
    group = session.get(FinanceGroup, group_id)
    if group is None:
        raise ApiError(404, "group_not_found", "Group not found")
    return group


def _active_count(session: Session, group_id: str) -> int:
    return int(
        session.scalar(
            select(func.count())
            .select_from(GroupMember)
            .where(GroupMember.group_id == group_id, GroupMember.is_active.is_(True))
        )
        or 0
    )


def create_group(session: Session, payload) -> FinanceGroup:
    now = datetime.now(UTC)
    group = FinanceGroup(
        id=new_uuid(),
        group_id=next_business_id(session, "group", "GROUP", 4),
        name=payload.name.strip(),
        created_date=payload.created_date,
        capacity_min=payload.capacity_min,
        capacity_max=payload.capacity_max,
        notes=payload.notes,
        status="active",
        created_at=now,
        updated_at=now,
    )
    session.add(group)
    session.commit()
    return group


def list_groups(session: Session, *, search: str | None, skip: int, limit: int):
    statement = select(FinanceGroup)
    count_statement = select(func.count()).select_from(FinanceGroup)
    if search:
        pattern = f"%{search.strip()}%"
        condition = or_(FinanceGroup.name.ilike(pattern), FinanceGroup.group_id.ilike(pattern))
        statement = statement.where(condition)
        count_statement = count_statement.where(condition)
    total = int(session.scalar(count_statement) or 0)
    rows = session.scalars(
        statement.order_by(FinanceGroup.created_at.desc()).offset(skip).limit(limit)
    ).all()
    return list(rows), total


def get_group(session: Session, group_id: str) -> FinanceGroup:
    return _group(session, group_id)


def update_group(session: Session, group_id: str, payload) -> FinanceGroup:
    group = _group(session, group_id)
    data = payload.model_dump(exclude_unset=True)
    if data.get("capacity_max") is not None and data["capacity_max"] < group.capacity_min:
        raise ApiError(422, "invalid_capacity", "capacity_max cannot be below capacity_min")
    if data.get("capacity_min") is not None and data["capacity_min"] > (
        data.get("capacity_max") or group.capacity_max
    ):
        raise ApiError(422, "invalid_capacity", "capacity_min cannot exceed capacity_max")
    for field, value in data.items():
        setattr(group, field, value)
    group.updated_at = datetime.now(UTC)
    session.add(group)
    session.commit()
    return group


def add_member(
    session: Session, group_id: str, customer_id: str, notes: str | None = None
) -> GroupMember:
    group = _group(session, group_id)
    if group.status != "active":
        raise ApiError(409, "group_inactive", "Cannot add members to an inactive group")
    customer = session.get(Customer, customer_id)
    if customer is None or customer.status != "active":
        raise ApiError(404, "customer_not_found", "Active customer not found")
    existing = session.scalar(
        select(GroupMember).where(
            GroupMember.group_id == group_id,
            GroupMember.customer_id == customer_id,
            GroupMember.is_active.is_(True),
        )
    )
    if existing is not None:
        raise ApiError(409, "already_member", "Customer is already an active group member")
    if _active_count(session, group_id) >= group.capacity_max:
        raise ApiError(422, "group_full", "Group has reached its configured capacity")

    member = GroupMember(
        id=new_uuid(),
        group_id=group_id,
        customer_id=customer_id,
        joined_at=datetime.now(UTC),
        is_active=True,
        notes=notes,
    )
    session.add(member)
    session.commit()
    return member


def remove_member(
    session: Session, group_id: str, customer_id: str, notes: str | None = None
) -> GroupMember:
    _group(session, group_id)
    member = session.scalar(
        select(GroupMember).where(
            GroupMember.group_id == group_id,
            GroupMember.customer_id == customer_id,
            GroupMember.is_active.is_(True),
        )
    )
    if member is None:
        raise ApiError(404, "membership_not_found", "Active membership not found")
    member.is_active = False
    member.left_at = datetime.now(UTC)
    if notes:
        member.notes = notes
    session.add(member)
    session.commit()
    return member


def list_members(session: Session, group_id: str, *, active_only: bool = True):
    _group(session, group_id)
    statement = select(GroupMember).where(GroupMember.group_id == group_id)
    if active_only:
        statement = statement.where(GroupMember.is_active.is_(True))
    rows = list(session.scalars(statement.order_by(GroupMember.joined_at.desc())).all())
    customer_ids = list({row.customer_id for row in rows})
    customers = {}
    if customer_ids:
        customers = {
            row.id: row
            for row in session.scalars(select(Customer).where(Customer.id.in_(customer_ids))).all()
        }
    return rows, customers


def customer_groups(session: Session, customer_id: str) -> list[FinanceGroup]:
    return list(
        session.scalars(
            select(FinanceGroup)
            .join(GroupMember, GroupMember.group_id == FinanceGroup.id)
            .where(GroupMember.customer_id == customer_id, GroupMember.is_active.is_(True))
        ).all()
    )


def summary(session: Session, group_id: str) -> dict:
    group = _group(session, group_id)
    return {
        "group_id": group.group_id,
        "name": group.name,
        "active_members": _active_count(session, group_id),
        "historical_members": int(
            session.scalar(
                select(func.count())
                .select_from(GroupMember)
                .where(GroupMember.group_id == group_id)
            )
            or 0
        ),
        "capacity_max": group.capacity_max,
        **dashboard_service.group_loan_totals(session, group.id),
    }
