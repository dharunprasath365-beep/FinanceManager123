"""Immutable financial transaction ledger + immutable payment allocations.

Transactions are append-only. Balances are derived from transactions +
allocations; nothing here is updated or deleted. Corrections are made with new
`adjustment`/`reversal` transactions, never by mutating history.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import UUIDPrimaryKeyMixin

MONEY = Numeric(18, 2)

# transaction types
TXN_PAYMENT = "payment"
TXN_ADVANCE = "advance"
TXN_ADVANCE_APPLIED = "advance_applied"
TXN_ADJUSTMENT = "adjustment"
TXN_REVERSAL = "reversal"


class Transaction(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "transactions"

    transaction_id: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    customer_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("customers.id", ondelete="RESTRICT"), index=True
    )
    loan_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("loans.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    group_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("finance_groups.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    type: Mapped[str] = mapped_column(String(24), index=True)
    amount: Mapped[Decimal] = mapped_column(MONEY)
    payment_date: Mapped[date] = mapped_column(Date, index=True)
    reference: Mapped[str | None] = mapped_column(String(120), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Allocation(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "allocations"

    transaction_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("transactions.id", ondelete="CASCADE"), index=True
    )
    installment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("loan_installments.id", ondelete="RESTRICT"), index=True
    )
    amount: Mapped[Decimal] = mapped_column(MONEY)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
