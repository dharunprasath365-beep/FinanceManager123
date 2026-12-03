"""Loan schemes, loans and generated weekly installments.

All money is ``Decimal`` backed by ``NUMERIC(18,2)``. Loan scheme terms are
snapshotted onto the loan at origination so later scheme edits never rewrite
existing financial history.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import UUIDPrimaryKeyMixin

MONEY = Numeric(18, 2)
RATE = Numeric(9, 4)


class LoanScheme(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "loan_schemes"

    scheme_id: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    interest_method: Mapped[str] = mapped_column(
        String(20), default="flat"
    )  # flat | reducing_balance
    weekly_interest_rate: Mapped[Decimal] = mapped_column(
        RATE, default=Decimal("0.0000")
    )  # percent per week
    duration_weeks: Mapped[int] = mapped_column(Integer, default=12)
    min_amount: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    max_amount: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    # Payment allocation policy used by Stage 6; recorded now, not applied in Stage 5.
    allocation_policy: Mapped[str] = mapped_column(String(20), default="oldest_first")
    # Late fees: none assumed; recorded but never applied in Stage 5.
    late_fee_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    late_fee_amount: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    grace_period_days: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(
        String(20), default="active", index=True
    )  # active | inactive
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Loan(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "loans"

    loan_id: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    customer_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("customers.id", ondelete="RESTRICT"), index=True
    )
    group_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("finance_groups.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    scheme_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("loan_schemes.id", ondelete="RESTRICT"), index=True
    )

    principal_amount: Mapped[Decimal] = mapped_column(MONEY)
    # scheme terms snapshotted at origination
    interest_method: Mapped[str] = mapped_column(String(20))
    weekly_interest_rate: Mapped[Decimal] = mapped_column(RATE)
    duration_weeks: Mapped[int] = mapped_column(Integer)
    allocation_policy: Mapped[str] = mapped_column(String(20), default="oldest_first")

    total_interest: Mapped[Decimal] = mapped_column(MONEY)
    total_payable: Mapped[Decimal] = mapped_column(MONEY)
    amount_paid: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0.00"))
    outstanding_amount: Mapped[Decimal] = mapped_column(MONEY)
    advance_balance: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0.00"))

    disbursement_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="active", index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class LoanInstallment(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "loan_installments"
    __table_args__ = (
        UniqueConstraint("loan_id", "installment_number", name="uq_loan_installments_number"),
    )

    loan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("loans.id", ondelete="CASCADE"), index=True
    )
    installment_number: Mapped[int] = mapped_column(Integer)
    due_date: Mapped[date] = mapped_column(Date, index=True)
    principal_amount: Mapped[Decimal] = mapped_column(MONEY)
    interest_amount: Mapped[Decimal] = mapped_column(MONEY)
    total_amount: Mapped[Decimal] = mapped_column(MONEY)
    paid_amount: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0.00"))
    outstanding_amount: Mapped[Decimal] = mapped_column(MONEY)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
