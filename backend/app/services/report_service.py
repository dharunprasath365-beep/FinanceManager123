"""Report queries returning plain row lists (money as strings, no floats)."""

from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.loan import Loan, LoanInstallment
from app.models.transaction import Transaction
from app.services.interest_engine import money_str

ZERO = Decimal("0.00")


def _m(value) -> str:
    return money_str(Decimal(value if value is not None else ZERO))


def loan_portfolio(session: Session) -> tuple[list[str], list[list]]:
    headers = [
        "loan_id",
        "customer_id",
        "group_id",
        "scheme_id",
        "interest_method",
        "weekly_interest_rate",
        "duration_weeks",
        "principal_amount",
        "total_interest",
        "total_payable",
        "amount_paid",
        "outstanding_amount",
        "advance_balance",
        "status",
        "disbursement_date",
    ]
    rows = session.scalars(select(Loan).order_by(Loan.created_at.desc())).all()
    data = [
        [
            loan.loan_id,
            loan.customer_id,
            loan.group_id or "",
            loan.scheme_id,
            loan.interest_method,
            str(loan.weekly_interest_rate),
            loan.duration_weeks,
            _m(loan.principal_amount),
            _m(loan.total_interest),
            _m(loan.total_payable),
            _m(loan.amount_paid),
            _m(loan.outstanding_amount),
            _m(loan.advance_balance),
            loan.status,
            loan.disbursement_date.isoformat(),
        ]
        for loan in rows
    ]
    return headers, data


def collections_report(session: Session, *, start: date, end: date) -> tuple[list[str], list[list]]:
    headers = [
        "transaction_id",
        "payment_date",
        "type",
        "customer_id",
        "loan_id",
        "amount",
        "reference",
    ]
    rows = session.scalars(
        select(Transaction)
        .where(Transaction.payment_date >= start, Transaction.payment_date <= end)
        .order_by(Transaction.payment_date, Transaction.transaction_id)
    ).all()
    data = [
        [
            txn.transaction_id,
            txn.payment_date.isoformat(),
            txn.type,
            txn.customer_id,
            txn.loan_id or "",
            _m(txn.amount),
            txn.reference or "",
        ]
        for txn in rows
    ]
    return headers, data


def overdue_report(session: Session, *, as_of: date) -> tuple[list[str], list[list]]:
    headers = [
        "loan_id",
        "installment_number",
        "due_date",
        "total_amount",
        "paid_amount",
        "outstanding_amount",
        "days_overdue",
    ]
    rows = session.execute(
        select(LoanInstallment, Loan.loan_id)
        .join(Loan, Loan.id == LoanInstallment.loan_id)
        .where(
            LoanInstallment.outstanding_amount > 0,
            LoanInstallment.due_date < as_of,
            LoanInstallment.status != "waived",
        )
        .order_by(LoanInstallment.due_date)
    ).all()
    data = [
        [
            loan_id,
            inst.installment_number,
            inst.due_date.isoformat(),
            _m(inst.total_amount),
            _m(inst.paid_amount),
            _m(inst.outstanding_amount),
            (as_of - inst.due_date).days,
        ]
        for inst, loan_id in rows
    ]
    return headers, data


def customer_loans_report(session: Session, customer_id: str) -> tuple[list[str], list[list]]:
    headers = [
        "loan_id",
        "scheme_id",
        "principal_amount",
        "total_payable",
        "amount_paid",
        "outstanding_amount",
        "status",
        "disbursement_date",
    ]
    rows = session.scalars(
        select(Loan).where(Loan.customer_id == customer_id).order_by(Loan.created_at.desc())
    ).all()
    data = [
        [
            loan.loan_id,
            loan.scheme_id,
            _m(loan.principal_amount),
            _m(loan.total_payable),
            _m(loan.amount_paid),
            _m(loan.outstanding_amount),
            loan.status,
            loan.disbursement_date.isoformat(),
        ]
        for loan in rows
    ]
    return headers, data
