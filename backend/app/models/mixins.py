"""Reusable ORM column mixins shared by all domain models."""

from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column


class UUIDPrimaryKeyMixin:
    """String UUID primary keys (portable across PostgreSQL and test SQLite)."""

    id: Mapped[str] = mapped_column(String(36), primary_key=True)


class TimestampMixin:
    """Timezone-aware creation/update timestamps supplied by the service layer."""

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
