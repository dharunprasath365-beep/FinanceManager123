"""Dashboard aggregates — all figures derived from real PostgreSQL/SQLite records.

No fabricated data. Money is Decimal -> 2-dp string. Counts are integers.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.models.group import FinanceGroup, GroupMember
from app.models.kyc import KycVerification
from app.models.loan import Loan, LoanInstallment, LoanScheme
from app.models.transaction import TXN_ADVANCE, TXN_PAYMENT, Transaction
from app.services.interest_engine import money_str, round_money

ZERO = Decimal("0.00")


def _scalar(session: Session, statement, default=0):
    return session.scalar(statement) or default


def dashboard(session: Session, *, as_of: date) -> dict:
    # customers
    total_customers = int(_scalar(session, select(func.count()).select_from(Customer)))
    active_customers = int(
        _scalar(
            session, select(func.count()).select_from(Customer).where(Customer.status == "active")
        )
    )
    archived_customers = int(
        _scalar(
            session, select(func.count()).select_from(Customer).where(Customer.status == "archived")
        )
    )
    kyc_verified = int(
        _scalar(
            session,
            select(func.count())
            .select_from(Customer)
            .where(
                Customer.id.in_(
                    select(KycVerification.customer_id).where(KycVerification.status == "verified")
                )
            ),
        )
    )

    # groups
    total_groups = int(_scalar(session, select(func.count()).select_from(FinanceGroup)))
    active_members = int(
        _scalar(
            session,
            select(func.count()).select_from(GroupMember).where(GroupMember.is_active.is_(True)),
        )
    )

    # schemes
    total_schemes = int(_scalar(session, select(func.count()).select_from(LoanScheme)))
    active_schemes = int(
        _scalar(
            session,
            select(func.count()).select_from(LoanScheme).where(LoanScheme.status == "active"),
        )
    )

    # loans
    active_loans = int(
        _scalar(session, select(func.count()).select_from(Loan).where(Loan.status == "active"))
    )
    closed_loans = int(
        _scalar(session, select(func.count()).select_from(Loan).where(Loan.status == "closed"))
    )
    total_principal = _money(
        _scalar(session, select(func.coalesce(func.sum(Loan.principal_amount), 0)), Decimal("0"))
    )
    total_payable = _money(
        _scalar(session, select(func.coalesce(func.sum(Loan.total_payable), 0)), Decimal("0"))
    )
    total_interest = _money(
        _scalar(session, select(func.coalesce(func.sum(Loan.total_interest), 0)), Decimal("0"))
    )
    amount_paid = _money(
        _scalar(session, select(func.coalesce(func.sum(Loan.amount_paid), 0)), Decimal("0"))
    )
    outstanding = _money(
        _scalar(session, select(func.coalesce(func.sum(Loan.outstanding_amount), 0)), Decimal("0"))
    )
    advance_balance = _money(
        _scalar(session, select(func.coalesce(func.sum(Loan.advance_balance), 0)), Decimal("0"))
    )

    # collections (cash) — payment type only for total_collected; advances separate
    total_collected = _money(
        _scalar(
            session,
            select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                Transaction.type == TXN_PAYMENT
            ),
            Decimal("0"),
        )
    )
    total_advances = _money(
        _scalar(
            session,
            select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                Transaction.type == TXN_ADVANCE
            ),
            Decimal("0"),
        )
    )
    payment_count = int(
        _scalar(
            session,
            select(func.count()).select_from(Transaction).where(Transaction.type == TXN_PAYMENT),
        )
    )
    transaction_count = int(_scalar(session, select(func.count()).select_from(Transaction)))

    # overdue
    overdue_amount = _money(
        _scalar(
            session,
            select(func.coalesce(func.sum(LoanInstallment.outstanding_amount), 0)).where(
                LoanInstallment.outstanding_amount > 0,
                LoanInstallment.due_date < as_of,
                LoanInstallment.status != "waived",
            ),
            Decimal("0"),
        )
    )
    overdue_count = int(
        _scalar(
            session,
            select(func.count())
            .select_from(LoanInstallment)
            .where(
                LoanInstallment.outstanding_amount > 0,
                LoanInstallment.due_date < as_of,
                LoanInstallment.status != "waived",
            ),
        )
    )

    return {
        "as_of": as_of.isoformat(),
        "customers": {
            "total": total_customers,
            "active": active_customers,
            "archived": archived_customers,
            "kyc_verified": kyc_verified,
        },
        "groups": {"total": total_groups, "active_members": active_members},
        "schemes": {"total": total_schemes, "active": active_schemes},
        "loans": {
            "active": active_loans,
            "closed": closed_loans,
            "total_principal": total_principal,
            "total_interest": total_interest,
            "total_payable": total_payable,
            "amount_paid": amount_paid,
            "outstanding": outstanding,
            "advance_balance": advance_balance,
        },
        "collections": {
            "total_collected": total_collected,
            "total_advances": total_advances,
            "payment_count": payment_count,
            "transaction_count": transaction_count,
        },
        "overdue": {"count": overdue_count, "amount": overdue_amount},
    }


def _money(value, default=ZERO) -> str:
    return money_str(round_money(Decimal(value if value is not None else default)))


def customer_loan_totals(session: Session, customer_id: str) -> dict:
    active = int(
        _scalar(
            session,
            select(func.count())
            .select_from(Loan)
            .where(Loan.customer_id == customer_id, Loan.status == "active"),
        )
    )
    outstanding = _money(
        _scalar(
            session,
            select(func.coalesce(func.sum(Loan.outstanding_amount), 0)).where(
                Loan.customer_id == customer_id, Loan.status != "cancelled"
            ),
            Decimal("0"),
        )
    )
    return {"active_loan_count": active, "outstanding_amount": outstanding}


def group_loan_totals(session: Session, group_id: str) -> dict:
    active = int(
        _scalar(
            session,
            select(func.count())
            .select_from(Loan)
            .where(Loan.group_id == group_id, Loan.status == "active"),
        )
    )
    outstanding = _money(
        _scalar(
            session,
            select(func.coalesce(func.sum(Loan.outstanding_amount), 0)).where(
                Loan.group_id == group_id, Loan.status != "cancelled"
            ),
            Decimal("0"),
        )
    )
    return {"active_loan_count": active, "outstanding_amount": outstanding}
