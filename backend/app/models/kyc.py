"""KYC consent records and verification attempts."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import JSON, DateTime, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import UUIDPrimaryKeyMixin


class KycConsentRecord(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "kyc_consent_records"

    customer_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("customers.id", ondelete="RESTRICT"), index=True
    )
    consent_type: Mapped[str] = mapped_column(String(40))  # photo_capture | face_comparison
    consent_text: Mapped[str] = mapped_column(JSON)
    consented_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class KycVerification(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "kyc_verifications"

    customer_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("customers.id", ondelete="RESTRICT"), index=True
    )
    document_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("identity_documents.id", ondelete="SET NULL"), nullable=True
    )
    photo_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("customer_photos.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(40), index=True)
    face_match_status: Mapped[str] = mapped_column(String(40), default="not_run")
    face_match_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    face_match_provider: Mapped[str | None] = mapped_column(String(64), nullable=True)
    face_match_details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    decision_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("admins.id", ondelete="SET NULL"), nullable=True
    )
    decision_by_actor_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    decision_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decision_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    attempt_number: Mapped[int] = mapped_column(default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
