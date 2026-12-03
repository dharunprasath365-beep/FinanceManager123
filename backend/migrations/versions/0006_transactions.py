"""Immutable transaction ledger + allocations.

Revision ID: 0006_transactions
Revises: 0005_loans
Create Date: 2026-12-02

All money NUMERIC(18,2). Transactions + allocations are append-only.
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0006_transactions"
down_revision: str | None = "0005_loans"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

MONEY = sa.Numeric(18, 2)


def upgrade() -> None:
    op.add_column("loans", sa.Column("advance_balance", MONEY, nullable=False, server_default="0.00"))

    op.create_table(
        "transactions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("transaction_id", sa.String(20), nullable=False),
        sa.Column("customer_id", sa.String(36), sa.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("loan_id", sa.String(36), sa.ForeignKey("loans.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("group_id", sa.String(36), sa.ForeignKey("finance_groups.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("type", sa.String(24), nullable=False),
        sa.Column("amount", MONEY, nullable=False),
        sa.Column("payment_date", sa.Date(), nullable=False),
        sa.Column("reference", sa.String(120), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by", sa.String(36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("transaction_id", name="uq_transactions_transaction_id"),
    )
    op.create_index("ix_transactions_transaction_id", "transactions", ["transaction_id"])
    op.create_index("ix_transactions_customer_id", "transactions", ["customer_id"])
    op.create_index("ix_transactions_loan_id", "transactions", ["loan_id"])
    op.create_index("ix_transactions_group_id", "transactions", ["group_id"])
    op.create_index("ix_transactions_type", "transactions", ["type"])
    op.create_index("ix_transactions_payment_date", "transactions", ["payment_date"])

    op.create_table(
        "allocations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("transaction_id", sa.String(36), sa.ForeignKey("transactions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("installment_id", sa.String(36), sa.ForeignKey("loan_installments.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("amount", MONEY, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_allocations_transaction_id", "allocations", ["transaction_id"])
    op.create_index("ix_allocations_installment_id", "allocations", ["installment_id"])


def downgrade() -> None:
    op.drop_table("allocations")
    op.drop_table("transactions")
    op.drop_column("loans", "advance_balance")
