"""Loan scheme business logic."""

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.models.loan import LoanScheme
from app.utils.id_generator import new_uuid, next_business_id


def create_scheme(session: Session, payload) -> LoanScheme:
    now = datetime.now(UTC)
    scheme = LoanScheme(
        id=new_uuid(),
        scheme_id=next_business_id(session, "scheme", "SCHEME", 4),
        name=payload.name.strip(),
        description=payload.description,
        interest_method=payload.interest_method,
        weekly_interest_rate=Decimal(payload.weekly_interest_rate),
        duration_weeks=payload.duration_weeks,
        min_amount=Decimal(payload.min_amount) if payload.min_amount is not None else None,
        max_amount=Decimal(payload.max_amount) if payload.max_amount is not None else None,
        allocation_policy=payload.allocation_policy,
        late_fee_enabled=payload.late_fee_enabled,
        late_fee_amount=Decimal(payload.late_fee_amount)
        if payload.late_fee_amount is not None
        else None,
        grace_period_days=payload.grace_period_days,
        status="active",
        created_at=now,
        updated_at=now,
    )
    session.add(scheme)
    session.commit()
    return scheme


def get_scheme(session: Session, scheme_id: str) -> LoanScheme:
    scheme = session.get(LoanScheme, scheme_id)
    if scheme is None:
        raise ApiError(404, "scheme_not_found", "Loan scheme not found")
    return scheme


def list_schemes(
    session: Session, *, search: str | None, skip: int, limit: int, status: str | None = None
):
    statement = select(LoanScheme)
    count_statement = select(func.count()).select_from(LoanScheme)
    conditions = []
    if search:
        pattern = f"%{search.strip()}%"
        conditions.append(or_(LoanScheme.name.ilike(pattern), LoanScheme.scheme_id.ilike(pattern)))
    if status:
        conditions.append(LoanScheme.status == status)
    for cond in conditions:
        statement = statement.where(cond)
        count_statement = count_statement.where(cond)
    total = int(session.scalar(count_statement) or 0)
    rows = session.scalars(
        statement.order_by(LoanScheme.created_at.desc()).offset(skip).limit(limit)
    ).all()
    return list(rows), total


def update_scheme(session: Session, scheme_id: str, payload) -> LoanScheme:
    scheme = get_scheme(session, scheme_id)
    data = payload.model_dump(exclude_unset=True)
    new_min = data.get("min_amount", scheme.min_amount)
    new_max = data.get("max_amount", scheme.max_amount)
    if new_min is not None and new_max is not None and Decimal(new_min) > Decimal(new_max):
        raise ApiError(422, "invalid_amount_bounds", "min_amount cannot exceed max_amount")
    for field, value in data.items():
        if (
            field in {"min_amount", "max_amount", "late_fee_amount", "weekly_interest_rate"}
            and value is not None
        ):
            value = Decimal(value)
        setattr(scheme, field, value)
    scheme.updated_at = datetime.now(UTC)
    session.add(scheme)
    session.commit()
    return scheme
