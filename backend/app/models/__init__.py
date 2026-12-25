"""SQLAlchemy ORM models. Alembic imports this package to register all tables."""

from app.core.database import Base
from app.models.admin import Admin, AdminSession
from app.models.audit_log import AuditLog
from app.models.auth_identity import AdminActorArchive, EmailOtpChallenge, OAuthIdentity, OAuthState
from app.models.counter import Counter
from app.models.customer import Customer
from app.models.customer_photo import CustomerPhoto
from app.models.group import FinanceGroup, GroupMember
from app.models.identity_document import IdentityDocument
from app.models.kyc import KycConsentRecord, KycVerification
from app.models.loan import Loan, LoanInstallment, LoanScheme
from app.models.transaction import Allocation, Transaction

__all__ = [
    "Admin",
    "AdminActorArchive",
    "AdminSession",
    "EmailOtpChallenge",
    "OAuthIdentity",
    "OAuthState",
    "AuditLog",
    "Base",
    "Counter",
    "Customer",
    "CustomerPhoto",
    "FinanceGroup",
    "GroupMember",
    "IdentityDocument",
    "KycConsentRecord",
    "KycVerification",
    "Loan",
    "LoanInstallment",
    "LoanScheme",
    "Allocation",
    "Transaction",
]
