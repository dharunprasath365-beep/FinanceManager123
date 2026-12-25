"""Track one-time administrator credential recovery.

Revision ID: 0009_admin_recovery_marker
Revises: 0008_admin_auth_providers
Create Date: 2026-12-25
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009_admin_recovery_marker"
down_revision: str | None = "0008_admin_auth_providers"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "admins",
        sa.Column("recovery_completed_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    raise RuntimeError(
        "Administrator recovery markers are permanent; this migration cannot be downgraded."
    )
