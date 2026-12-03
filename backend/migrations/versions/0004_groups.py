"""Finance groups and historical membership.

Revision ID: 0004_groups
Revises: 0003_customers_kyc
Create Date: 2026-12-02
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0004_groups"
down_revision: str | None = "0003_customers_kyc"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "finance_groups",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("group_id", sa.String(16), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("created_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("capacity_min", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("capacity_max", sa.Integer(), nullable=False, server_default="100"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("group_id", name="uq_finance_groups_group_id"),
    )
    op.create_index("ix_finance_groups_group_id", "finance_groups", ["group_id"])
    op.create_index("ix_finance_groups_status", "finance_groups", ["status"])

    op.create_table(
        "group_members",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("group_id", sa.String(36), sa.ForeignKey("finance_groups.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("customer_id", sa.String(36), sa.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("left_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("notes", sa.Text(), nullable=True),
    )
    op.create_index("ix_group_members_group_id", "group_members", ["group_id"])
    op.create_index("ix_group_members_customer_id", "group_members", ["customer_id"])


def downgrade() -> None:
    op.drop_table("group_members")
    op.drop_table("finance_groups")
