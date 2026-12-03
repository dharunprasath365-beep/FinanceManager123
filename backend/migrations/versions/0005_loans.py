"""Loan schemes, loans, weekly installments.

Revision ID: 0005_loans
Revises: 0004_groups
Create Date: 2026-12-02

All money uses NUMERIC(18,2). Rates use NUMERIC(9,4).
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0005_loans"
down_revision: str | None = "0004_groups"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

MONEY = sa.Numeric(18, 2)
RATE = sa.Numeric(9, 4)


def upgrade() -> None:
    op.create_table(
        "loan_schemes",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("scheme_id", sa.String(20), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("interest_method", sa.String(20), nullable=False, server_default="flat"),
        sa.Column("weekly_interest_rate", RATE, nullable=False, server_default="0.0000"),
        sa.Column("duration_weeks", sa.Integer(), nullable=False, server_default="12"),
        sa.Column("min_amount", MONEY, nullable=True),
        sa.Column("max_amount", MONEY, nullable=True),
        sa.Column("allocation_policy", sa.String(20), nullable=False, server_default="oldest_first"),
        sa.Column("late_fee_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("late_fee_amount", MONEY, nullable=True),
        sa.Column("grace_period_days", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("scheme_id", name="uq_loan_schemes_scheme_id"),
    )
    op.create_index("ix_loan_schemes_scheme_id", "loan_schemes", ["scheme_id"])
    op.create_index("ix_loan_schemes_status", "loan_schemes", ["status"])

    op.create_table(
        "loans",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("loan_id", sa.String(20), nullable=False),
        sa.Column("customer_id", sa.String(36), sa.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("group_id", sa.String(36), sa.ForeignKey("finance_groups.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("scheme_id", sa.String(36), sa.ForeignKey("loan_schemes.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("principal_amount", MONEY, nullable=False),
        sa.Column("interest_method", sa.String(20), nullable=False),
        sa.Column("weekly_interest_rate", RATE, nullable=False),
        sa.Column("duration_weeks", sa.Integer(), nullable=False),
        sa.Column("allocation_policy", sa.String(20), nullable=False, server_default="oldest_first"),
        sa.Column("total_interest", MONEY, nullable=False),
        sa.Column("total_payable", MONEY, nullable=False),
        sa.Column("amount_paid", MONEY, nullable=False, server_default="0.00"),
        sa.Column("outstanding_amount", MONEY, nullable=False),
        sa.Column("disbursement_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("loan_id", name="uq_loans_loan_id"),
    )
    op.create_index("ix_loans_loan_id", "loans", ["loan_id"])
    op.create_index("ix_loans_customer_id", "loans", ["customer_id"])
    op.create_index("ix_loans_group_id", "loans", ["group_id"])
    op.create_index("ix_loans_scheme_id", "loans", ["scheme_id"])
    op.create_index("ix_loans_status", "loans", ["status"])

    op.create_table(
        "loan_installments",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("loan_id", sa.String(36), sa.ForeignKey("loans.id", ondelete="CASCADE"), nullable=False),
        sa.Column("installment_number", sa.Integer(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("principal_amount", MONEY, nullable=False),
        sa.Column("interest_amount", MONEY, nullable=False),
        sa.Column("total_amount", MONEY, nullable=False),
        sa.Column("paid_amount", MONEY, nullable=False, server_default="0.00"),
        sa.Column("outstanding_amount", MONEY, nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("loan_id", "installment_number", name="uq_loan_installments_number"),
    )
    op.create_index("ix_loan_installments_loan_id", "loan_installments", ["loan_id"])
    op.create_index("ix_loan_installments_due_date", "loan_installments", ["due_date"])
    op.create_index("ix_loan_installments_status", "loan_installments", ["status"])


def downgrade() -> None:
    op.drop_table("loan_installments")
    op.drop_table("loans")
    op.drop_table("loan_schemes")
