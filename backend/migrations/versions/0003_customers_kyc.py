"""Customer master data, KYC documents/photos, consents, verifications and ID counters.

Revision ID: 0003_customers_kyc
Revises: 0002_audit_logs
Create Date: 2026-12-02
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0003_customers_kyc"
down_revision: str | None = "0002_audit_logs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "counters",
        sa.Column("name", sa.String(32), primary_key=True),
        sa.Column("value", sa.Integer(), nullable=False, server_default="0"),
    )
    op.bulk_insert(
        sa.table("counters", sa.column("name", sa.String), sa.column("value", sa.Integer)),
        [{"name": "customer", "value": 0}, {"name": "group", "value": 0},
         {"name": "loan", "value": 0}, {"name": "transaction", "value": 0}],
    )

    op.create_table(
        "customers",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("customer_id", sa.String(16), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("phone", sa.String(20), nullable=False),
        sa.Column("alt_phone", sa.String(20), nullable=True),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("city", sa.String(120), nullable=False),
        sa.Column("state", sa.String(120), nullable=False),
        sa.Column("pin_code", sa.String(10), nullable=False),
        sa.Column("preferred_language", sa.String(5), nullable=False, server_default="en"),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("internal_notes", sa.Text(), nullable=True),
        sa.Column("registered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("customer_id", name="uq_customers_customer_id"),
        sa.UniqueConstraint("phone", name="uq_customers_phone"),
    )
    op.create_index("ix_customers_customer_id", "customers", ["customer_id"])
    op.create_index("ix_customers_phone", "customers", ["phone"])
    op.create_index("ix_customers_status", "customers", ["status"])

    op.create_table(
        "identity_documents",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("customer_id", sa.String(36), sa.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("document_type", sa.String(40), nullable=False),
        sa.Column("document_number_encrypted", sa.String(512), nullable=True),
        sa.Column("document_number_masked", sa.String(64), nullable=True),
        sa.Column("front_storage_ref", sa.String(128), nullable=False),
        sa.Column("back_storage_ref", sa.String(128), nullable=True),
        sa.Column("front_mime", sa.String(64), nullable=False),
        sa.Column("back_mime", sa.String(64), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("uploaded_by", sa.String(36), nullable=False),
    )
    op.create_index("ix_identity_documents_customer_id", "identity_documents", ["customer_id"])

    op.create_table(
        "kyc_consent_records",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("customer_id", sa.String(36), sa.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("consent_type", sa.String(40), nullable=False),
        sa.Column("consent_text", sa.JSON(), nullable=False),
        sa.Column("consented_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_kyc_consent_records_customer_id", "kyc_consent_records", ["customer_id"])

    op.create_table(
        "customer_photos",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("customer_id", sa.String(36), sa.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("storage_ref", sa.String(128), nullable=False),
        sa.Column("mime_type", sa.String(64), nullable=False),
        sa.Column("consent_id", sa.String(36), sa.ForeignKey("kyc_consent_records.id", ondelete="SET NULL"), nullable=True),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_index("ix_customer_photos_customer_id", "customer_photos", ["customer_id"])

    op.create_table(
        "kyc_verifications",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("customer_id", sa.String(36), sa.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("document_id", sa.String(36), sa.ForeignKey("identity_documents.id", ondelete="SET NULL"), nullable=True),
        sa.Column("photo_id", sa.String(36), sa.ForeignKey("customer_photos.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("face_match_status", sa.String(40), nullable=False, server_default="not_run"),
        sa.Column("face_match_score", sa.Numeric(5, 2), nullable=True),
        sa.Column("face_match_provider", sa.String(64), nullable=True),
        sa.Column("face_match_details", sa.JSON(), nullable=True),
        sa.Column("decision_by", sa.String(36), sa.ForeignKey("admins.id", ondelete="SET NULL"), nullable=True),
        sa.Column("decision_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decision_reason", sa.String(500), nullable=True),
        sa.Column("attempt_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_kyc_verifications_customer_id", "kyc_verifications", ["customer_id"])
    op.create_index("ix_kyc_verifications_status", "kyc_verifications", ["status"])


def downgrade() -> None:
    op.drop_table("kyc_verifications")
    op.drop_table("kyc_consent_records")
    op.drop_table("customer_photos")
    op.drop_table("identity_documents")
    op.drop_table("customers")
    op.drop_table("counters")
