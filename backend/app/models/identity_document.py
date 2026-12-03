"""Encrypted identity document metadata. Only private storage references are kept."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import UUIDPrimaryKeyMixin


class IdentityDocument(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "identity_documents"

    customer_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("customers.id", ondelete="RESTRICT"), index=True
    )
    document_type: Mapped[str] = mapped_column(String(40))
    # Encrypted envelope + masked display value. Full identifiers are never returned.
    document_number_encrypted: Mapped[str | None] = mapped_column(String(512), nullable=True)
    document_number_masked: Mapped[str | None] = mapped_column(String(64), nullable=True)
    front_storage_ref: Mapped[str] = mapped_column(String(128))
    back_storage_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    front_mime: Mapped[str] = mapped_column(String(64))
    back_mime: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    uploaded_by: Mapped[str] = mapped_column(String(36))
