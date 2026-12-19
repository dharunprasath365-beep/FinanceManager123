"""Guard one-time first-administrator registration.

Revision ID: 0007_first_admin_registration
Revises: 0006_transactions
Create Date: 2026-12-19
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007_first_admin_registration"
down_revision: str | None = "0006_transactions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "admins",
        sa.Column(
            "registration_claimed",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
    )
    op.create_index(
        "uq_admins_registration_claimed",
        "admins",
        ["registration_claimed"],
        unique=True,
        postgresql_where=sa.text("registration_claimed IS TRUE"),
        sqlite_where=sa.text("registration_claimed = 1"),
    )


def downgrade() -> None:
    op.drop_index("uq_admins_registration_claimed", table_name="admins")
    op.drop_column("admins", "registration_claimed")
