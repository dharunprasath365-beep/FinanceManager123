"""Collection + allocation service. Builds on the pure allocation engine.

Transactions are immutable; installment/loan aggregates are recomputed from
paid allocations (transaction-based balances). Advance is a separate liability
tracked in loan.advance_balance and is NOT counted as completed repayment.
"""

from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.models.loan import Loan, LoanInstallment
from app.models.transaction import (
    TXN_ADVANCE_APPLIED,
    TXN_PAYMENT,
    Allocation,
    Transaction,
)
from app.services import allocation_engine, interest_engine, loan_service
from app.services.allocation_engine import ManualAllocation, PendingInstallment
from app.utils.id_generator import new_uuid, next_business_id

ZERO = Decimal("0.00")


def _pending(session: Session, loan_id: str) -> list[LoanInstallment]:
    return list(
        session.scalars(
            select(LoanInstallment)
            .where(LoanInstallment.loan_id == loan_id, LoanInstallment.outstanding_amount > 0)
            .order_by(LoanInstallment.due_date, LoanInstallment.installment_number)
        ).all()
    )


def _installment_status(inst: LoanInstallment) -> str:
    if inst.outstanding_amount <= 0:
        return "paid"
    if inst.paid_amount > 0:
        return "partial"
    return "pending"


def _recompute_loan(session: Session, loan: Loan) -> None:
    installments = session.scalars(
        select(LoanInstallment).where(LoanInstallment.loan_id == loan.id)
    ).all()
    amount_paid = interest_engine.round_money(
        sum((Decimal(i.paid_amount) for i in installments), ZERO)
    )
    outstanding = interest_engine.round_money(
        sum((Decimal(i.outstanding_amount) for i in installments), ZERO)
    )
    loan.amount_paid = amount_paid
    # transaction-based: sum of installment outstanding (reflects payments,
    # advance applications AND immutable adjustments)
    loan.outstanding_amount = outstanding
    if loan.outstanding_amount < ZERO:
        loan.outstanding_amount = ZERO
    if loan.status not in ("cancelled",):
        loan.status = "closed" if loan.outstanding_amount <= ZERO else "active"
    loan.updated_at = datetime.now(UTC)
    session.add(loan)


def _apply_to_installment(session: Session, inst: LoanInstallment, amount: Decimal) -> None:
    amount = interest_engine.round_money(amount)
    inst.paid_amount = interest_engine.round_money(Decimal(inst.paid_amount) + amount)
    inst.outstanding_amount = interest_engine.round_money(
        Decimal(inst.total_amount) - Decimal(inst.paid_amount)
    )
    if inst.outstanding_amount < ZERO:
        inst.outstanding_amount = ZERO
    inst.status = _installment_status(inst)
    session.add(inst)


def record_payment(
    session: Session, loan_id: str, payload, admin_id: str | None = None
) -> Transaction:
    loan = loan_service.get_loan(session, loan_id)
    if loan.status == "cancelled":
        raise ApiError(422, "loan_cancelled", "Cannot collect on a cancelled loan")
    if loan.status == "closed":
        raise ApiError(422, "loan_closed", "Loan is already fully paid")

    amount = interest_engine.round_money(Decimal(payload.amount))
    if amount <= 0:
        raise ApiError(422, "invalid_amount", "Payment amount must be positive")
    if not amount.is_finite():
        raise ApiError(422, "invalid_amount", "Payment amount must be finite")

    policy = payload.allocation_policy or loan.allocation_policy or "oldest_first"
    payment_date = payload.payment_date

    pending_rows = _pending(session, loan_id)
    pending = [
        PendingInstallment(
            id=i.id,
            due_date=i.due_date,
            installment_number=i.installment_number,
            outstanding_amount=Decimal(i.outstanding_amount),
        )
        for i in pending_rows
    ]
    by_id = {i.id: i for i in pending_rows}

    manual = None
    if policy == "manual":
        raw = payload.allocations or []
        manual = [
            ManualAllocation(installment_id=a.installment_id, amount=Decimal(a.amount)) for a in raw
        ]
        if not manual:
            raise ApiError(
                422, "manual_allocations_required", "manual policy requires explicit allocations"
            )

    try:
        result = allocation_engine.allocate(
            pending=pending, amount=amount, policy=policy, payment_date=payment_date, manual=manual
        )
    except ValueError as exc:
        raise ApiError(422, "allocation_error", str(exc)) from exc

    now = datetime.now(UTC)
    txn = Transaction(
        id=new_uuid(),
        transaction_id=next_business_id(session, "transaction", "TXN", 6),
        customer_id=loan.customer_id,
        loan_id=loan.id,
        group_id=loan.group_id,
        type=TXN_PAYMENT,
        amount=amount,
        payment_date=payment_date,
        reference=payload.reference,
        notes=payload.notes,
        created_by=admin_id,
        created_at=now,
    )
    session.add(txn)
    session.flush()

    for installment_id, alloc_amount in result.allocations:
        session.add(
            Allocation(
                id=new_uuid(),
                transaction_id=txn.id,
                installment_id=installment_id,
                amount=alloc_amount,
                created_at=now,
            )
        )
        inst = by_id.get(installment_id)
        if inst is not None:
            _apply_to_installment(session, inst, alloc_amount)

    # advance: separate liability; not counted as completed repayment
    if result.advance > ZERO:
        loan.advance_balance = interest_engine.round_money(
            Decimal(loan.advance_balance) + result.advance
        )

    _recompute_loan(session, loan)

    # future_allocate: automatically apply advance to upcoming installments
    if policy == "future_allocate" and loan.advance_balance > ZERO:
        _apply_advance_to_upcoming(session, loan, payment_date, admin_id)

    session.commit()
    session.refresh(txn)
    return txn


def _apply_advance_to_upcoming(
    session: Session, loan: Loan, payment_date: date, admin_id: str | None
) -> None:
    advance = interest_engine.round_money(Decimal(loan.advance_balance))
    if advance <= 0:
        return
    upcoming = [i for i in _pending(session, loan.id) if i.due_date > payment_date]
    upcoming.sort(key=lambda x: (x.due_date, x.installment_number))
    if not upcoming:
        return

    now = datetime.now(UTC)
    applied_total = ZERO
    adv_txn = Transaction(
        id=new_uuid(),
        transaction_id=next_business_id(session, "transaction", "TXN", 6),
        customer_id=loan.customer_id,
        loan_id=loan.id,
        group_id=loan.group_id,
        type=TXN_ADVANCE_APPLIED,
        amount=ZERO,  # finalized below
        payment_date=payment_date,
        notes="Advance automatically applied to upcoming installments",
        created_by=admin_id,
        created_at=now,
    )
    session.add(adv_txn)
    session.flush()

    for inst in upcoming:
        if advance <= ZERO:
            break
        take = min(advance, Decimal(inst.outstanding_amount))
        if take <= 0:
            continue
        session.add(
            Allocation(
                id=new_uuid(),
                transaction_id=adv_txn.id,
                installment_id=inst.id,
                amount=take,
                created_at=now,
            )
        )
        _apply_to_installment(session, inst, take)
        advance = interest_engine.round_money(advance - take)
        applied_total = interest_engine.round_money(applied_total + take)

    if applied_total > ZERO:
        adv_txn.amount = applied_total
        loan.advance_balance = interest_engine.round_money(
            Decimal(loan.advance_balance) - applied_total
        )
        _recompute_loan(session, loan)
    else:
        session.delete(adv_txn)


def apply_advance(
    session: Session, loan_id: str, payment_date: date, admin_id: str | None = None
) -> Loan:
    """Explicitly apply advance balance to upcoming installments."""
    loan = loan_service.get_loan(session, loan_id)
    if loan.advance_balance <= ZERO:
        raise ApiError(422, "no_advance", "No advance balance to apply")
    _apply_advance_to_upcoming(session, loan, payment_date, admin_id)
    _recompute_loan(session, loan)
    session.commit()
    session.refresh(loan)
    return loan


def advance_balance(session: Session, loan_id: str) -> Decimal:
    loan = loan_service.get_loan(session, loan_id)
    return interest_engine.round_money(Decimal(loan.advance_balance))


def ledger(
    session: Session,
    *,
    customer_id: str | None = None,
    loan_id: str | None = None,
    limit: int = 200,
):
    statement = select(Transaction)
    if customer_id:
        statement = statement.where(Transaction.customer_id == customer_id)
    if loan_id:
        statement = statement.where(Transaction.loan_id == loan_id)
    rows = list(
        session.scalars(
            statement.order_by(
                Transaction.created_at.desc(), Transaction.transaction_id.desc()
            ).limit(limit)
        ).all()
    )
    return rows


def overdue_installments(
    session: Session, *, loan_id: str | None = None, as_of: date
) -> list[LoanInstallment]:
    statement = select(LoanInstallment).where(
        LoanInstallment.outstanding_amount > 0,
        LoanInstallment.due_date < as_of,
        LoanInstallment.status != "waived",
    )
    if loan_id:
        statement = statement.where(LoanInstallment.loan_id == loan_id)
    return list(session.scalars(statement.order_by(LoanInstallment.due_date)).all())


def total_collected(
    session: Session, *, loan_id: str | None = None, customer_id: str | None = None
) -> Decimal:
    statement = (
        select(func.coalesce(func.sum(Allocation.amount), 0))
        .select_from(Allocation)
        .join(Transaction, Transaction.id == Allocation.transaction_id)
    )
    if loan_id:
        statement = statement.where(Transaction.loan_id == loan_id)
    if customer_id:
        statement = statement.where(Transaction.customer_id == customer_id)
    collected = Decimal(session.scalar(statement) or 0)
    reversal_stmt = select(func.coalesce(func.sum(Transaction.amount), 0)).where(
        Transaction.type == "reversal"
    )
    if loan_id:
        reversal_stmt = reversal_stmt.where(Transaction.loan_id == loan_id)
    if customer_id:
        reversal_stmt = reversal_stmt.where(Transaction.customer_id == customer_id)
    collected -= Decimal(session.scalar(reversal_stmt) or 0)
    return interest_engine.round_money(collected)


def adjustment(
    session: Session,
    loan_id: str,
    *,
    items: list,
    effective_date: date,
    notes: str | None,
    admin_id: str | None,
) -> Transaction:
    """Immutable credit/waiver reducing selected installment outstanding.

    Original totals are never rewritten; an `adjustment` transaction +
    allocations are appended and loan aggregates recomputed from installments.
    """
    from app.models.transaction import TXN_ADJUSTMENT

    loan = loan_service.get_loan(session, loan_id)
    total = interest_engine.round_money(
        sum((interest_engine.round_money(Decimal(i.amount)) for i in items), ZERO)
    )
    if total <= 0:
        raise ApiError(422, "invalid_amount", "Adjustment amount must be positive")

    now = datetime.now(UTC)
    txn = Transaction(
        id=new_uuid(),
        transaction_id=next_business_id(session, "transaction", "TXN", 6),
        customer_id=loan.customer_id,
        loan_id=loan.id,
        group_id=loan.group_id,
        type=TXN_ADJUSTMENT,
        amount=total,
        payment_date=effective_date,
        notes=notes,
        created_by=admin_id,
        created_at=now,
    )
    session.add(txn)
    session.flush()
    for item in items:
        inst = session.get(LoanInstallment, item.installment_id)
        if inst is None or inst.loan_id != loan.id:
            raise ApiError(422, "invalid_installment", "Installment does not belong to this loan")
        amount = interest_engine.round_money(Decimal(item.amount))
        if amount <= 0 or amount > Decimal(inst.outstanding_amount):
            raise ApiError(422, "invalid_amount", "Adjustment exceeds installment outstanding")
        session.add(
            Allocation(
                id=new_uuid(),
                transaction_id=txn.id,
                installment_id=inst.id,
                amount=amount,
                created_at=now,
            )
        )
        inst.outstanding_amount = interest_engine.round_money(
            Decimal(inst.outstanding_amount) - amount
        )
        inst.status = _installment_status(inst)
        session.add(inst)
    _recompute_loan(session, loan)
    session.commit()
    session.refresh(txn)
    return txn


def reversal(
    session: Session,
    transaction_id: str,
    *,
    effective_date: date,
    notes: str | None,
    admin_id: str | None,
) -> Transaction:
    """Reverse a prior payment: unwind its allocations, keep original history."""
    from app.models.transaction import TXN_REVERSAL

    original = session.scalar(
        select(Transaction).where(Transaction.transaction_id == transaction_id)
    )
    if original is None:
        raise ApiError(404, "transaction_not_found", "Transaction not found")
    if original.type != TXN_PAYMENT:
        raise ApiError(422, "not_reversible", "Only payment transactions can be reversed")
    if session.scalar(
        select(func.count())
        .select_from(Transaction)
        .where(Transaction.type == TXN_REVERSAL, Transaction.reference == transaction_id)
    ):
        raise ApiError(409, "already_reversed", "Transaction is already reversed")
    if original.loan_id is None:
        raise ApiError(422, "not_reversible", "Transaction has no linked loan")
    loan = session.get(Loan, original.loan_id)
    if loan is None:
        raise ApiError(404, "loan_not_found", "Loan not found")

    allocs = session.scalars(
        select(Allocation).where(Allocation.transaction_id == original.id)
    ).all()
    if not allocs:
        raise ApiError(422, "not_reversible", "Transaction has no allocations to reverse")

    now = datetime.now(UTC)
    total = interest_engine.round_money(sum((Decimal(a.amount) for a in allocs), ZERO))
    txn = Transaction(
        id=new_uuid(),
        transaction_id=next_business_id(session, "transaction", "TXN", 6),
        customer_id=original.customer_id,
        loan_id=original.loan_id,
        group_id=original.group_id,
        type=TXN_REVERSAL,
        amount=total,
        payment_date=effective_date,
        reference=transaction_id,
        notes=notes,
        created_by=admin_id,
        created_at=now,
    )
    session.add(txn)
    for alloc in allocs:
        inst = session.get(LoanInstallment, alloc.installment_id)
        if inst is None:
            continue
        amount = interest_engine.round_money(Decimal(alloc.amount))
        inst.paid_amount = interest_engine.round_money(Decimal(inst.paid_amount) - amount)
        if inst.paid_amount < ZERO:
            inst.paid_amount = ZERO
        inst.outstanding_amount = interest_engine.round_money(
            Decimal(inst.outstanding_amount) + amount
        )
        if inst.outstanding_amount < ZERO:
            inst.outstanding_amount = ZERO
        inst.status = _installment_status(inst)
        session.add(inst)
    _recompute_loan(session, loan)
    session.commit()
    session.refresh(txn)
    return txn


def refresh_overdue(session: Session, *, as_of: date) -> int:
    """Persist overdue status on unpaid installments past due."""
    rows = session.scalars(
        select(LoanInstallment).where(
            LoanInstallment.outstanding_amount > 0,
            LoanInstallment.due_date < as_of,
            LoanInstallment.status.in_(["pending", "partial"]),
        )
    ).all()
    for inst in rows:
        inst.status = "overdue"
        session.add(inst)
    session.commit()
    return len(rows)
