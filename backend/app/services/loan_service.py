"""Loan origination + schedule persistence. Financial math lives in interest_engine."""

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.models.customer import Customer
from app.models.group import GroupMember
from app.models.loan import Loan, LoanInstallment
from app.services import interest_engine, loan_scheme_service
from app.utils.id_generator import new_uuid, next_business_id

ZERO = Decimal("0.00")


def create_loan(session: Session, payload) -> Loan:
    scheme = loan_scheme_service.get_scheme(session, payload.scheme_id)
    if scheme.status != "active":
        raise ApiError(422, "scheme_inactive", "Loan scheme is inactive")

    customer = session.get(Customer, payload.customer_id)
    if customer is None:
        raise ApiError(404, "customer_not_found", "Customer not found")
    if customer.status != "active":
        raise ApiError(422, "customer_inactive", "Customer is not active")

    principal = interest_engine.round_money(Decimal(payload.principal_amount))

    if scheme.min_amount is not None and principal < Decimal(scheme.min_amount):
        raise ApiError(422, "amount_below_minimum", "Principal is below scheme minimum")
    if scheme.max_amount is not None and principal > Decimal(scheme.max_amount):
        raise ApiError(422, "amount_above_maximum", "Principal exceeds scheme maximum")

    group_id = payload.group_id
    if group_id:
        member = session.scalar(
            select(GroupMember).where(
                GroupMember.group_id == group_id,
                GroupMember.customer_id == payload.customer_id,
                GroupMember.is_active.is_(True),
            )
        )
        if member is None:
            raise ApiError(
                422, "not_group_member", "Customer is not an active member of this group"
            )

    duration_weeks = payload.duration_weeks or scheme.duration_weeks

    schedule = interest_engine.calculate_schedule(
        principal=principal,
        weekly_interest_rate=Decimal(scheme.weekly_interest_rate),
        duration_weeks=duration_weeks,
        interest_method=scheme.interest_method,
        disbursement_date=payload.disbursement_date,
    )

    now = datetime.now(UTC)
    loan = Loan(
        id=new_uuid(),
        loan_id=next_business_id(session, "loan", "LOAN", 6),
        customer_id=customer.id,
        group_id=group_id,
        scheme_id=scheme.id,
        principal_amount=schedule.principal,
        interest_method=schedule.interest_method,
        weekly_interest_rate=schedule.weekly_interest_rate,
        duration_weeks=schedule.duration_weeks,
        allocation_policy=scheme.allocation_policy,
        total_interest=schedule.total_interest,
        total_payable=schedule.total_payable,
        amount_paid=ZERO,
        outstanding_amount=schedule.total_payable,
        disbursement_date=payload.disbursement_date,
        status="active",
        notes=payload.notes,
        created_at=now,
        updated_at=now,
    )
    session.add(loan)
    session.flush()

    for line in schedule.installments:
        session.add(
            LoanInstallment(
                id=new_uuid(),
                loan_id=loan.id,
                installment_number=line.installment_number,
                due_date=line.due_date,
                principal_amount=line.principal_amount,
                interest_amount=line.interest_amount,
                total_amount=line.total_amount,
                paid_amount=ZERO,
                outstanding_amount=line.total_amount,
                status="pending",
                created_at=now,
            )
        )
    session.commit()
    return loan


def get_loan(session: Session, loan_id: str) -> Loan:
    loan = session.get(Loan, loan_id)
    if loan is None:
        raise ApiError(404, "loan_not_found", "Loan not found")
    return loan


def list_loans(
    session: Session,
    *,
    search: str | None,
    skip: int,
    limit: int,
    customer_id: str | None = None,
    group_id: str | None = None,
    scheme_id: str | None = None,
    status: str | None = None,
):
    statement = select(Loan)
    count_statement = select(func.count()).select_from(Loan)
    conditions = []
    if search:
        pattern = f"%{search.strip()}%"
        conditions.append(or_(Loan.loan_id.ilike(pattern), Loan.notes.ilike(pattern)))
    if customer_id:
        conditions.append(Loan.customer_id == customer_id)
    if group_id:
        conditions.append(Loan.group_id == group_id)
    if scheme_id:
        conditions.append(Loan.scheme_id == scheme_id)
    if status:
        conditions.append(Loan.status == status)
    for cond in conditions:
        statement = statement.where(cond)
        count_statement = count_statement.where(cond)
    total = int(session.scalar(count_statement) or 0)
    rows = session.scalars(
        statement.order_by(Loan.created_at.desc()).offset(skip).limit(limit)
    ).all()
    return list(rows), total


def schedule(session: Session, loan_id: str) -> list[LoanInstallment]:
    get_loan(session, loan_id)
    return list(
        session.scalars(
            select(LoanInstallment)
            .where(LoanInstallment.loan_id == loan_id)
            .order_by(LoanInstallment.installment_number)
        ).all()
    )
