"""Private, one-time administrator credential recovery."""

import hmac
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from pydantic import ValidationError
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.security import hash_password
from app.models.admin import Admin, AdminSession
from app.models.auth_identity import EmailOtpChallenge, OAuthIdentity, OAuthState
from app.schemas.auth import AdminRecoveryRequest, validate_admin_email
from app.services import auth_service
from app.services.audit_service import record as audit_record
from app.utils.id_generator import new_uuid

MAX_RECOVERY_OTP_ATTEMPTS = 5
MAX_RECOVERY_OTP_TTL_MINUTES = 10


@dataclass
class RecoveryOtpChallenge:
    email: str
    challenge_id: str
    code_hash: str
    expires_at: datetime
    attempts: int = 0
    consumed: bool = False


def _validated_recovery_details(email: str, new_password: str) -> tuple[str, str]:
    try:
        payload = AdminRecoveryRequest(email=email, new_password=new_password)
    except ValidationError as exc:
        raise ApiError(
            422, "invalid_recovery_details", "Recovery email or password is invalid"
        ) from exc
    return str(payload.email).lower(), payload.new_password


def assert_recovery_available(session: Session) -> Admin:
    """Require one active admin whose one-time recovery has not been used."""

    admins = session.scalars(select(Admin).where(Admin.is_active.is_(True))).all()
    if len(admins) != 1:
        raise ApiError(
            409,
            "admin_recovery_unavailable",
            "Recovery requires exactly one active administrator",
        )
    admin = admins[0]
    if admin.recovery_completed_at is not None:
        raise ApiError(
            409,
            "admin_recovery_used",
            "Administrator recovery has already been completed",
        )
    return admin


def begin_recovery_otp(email: str) -> RecoveryOtpChallenge:
    try:
        normalized_email = validate_admin_email(email)
    except ValidationError as exc:
        raise ApiError(422, "invalid_recovery_email", "Recovery email is invalid") from exc
    challenge_id = new_uuid()
    code = f"{secrets.randbelow(1_000_000):06d}"
    ttl_minutes = min(get_settings().otp_ttl_minutes, MAX_RECOVERY_OTP_TTL_MINUTES)
    expires_at = datetime.now(UTC) + timedelta(minutes=ttl_minutes)
    auth_service.send_email_otp(
        normalized_email,
        code,
        purpose="recovery",
        ttl_minutes=ttl_minutes,
    )
    return RecoveryOtpChallenge(
        email=normalized_email,
        challenge_id=challenge_id,
        code_hash=auth_service.otp_digest(challenge_id, code),
        expires_at=expires_at,
    )


def _verify_recovery_otp(
    challenge: RecoveryOtpChallenge,
    supplied_code: str,
    *,
    now: datetime,
) -> None:
    if (
        challenge.consumed
        or now >= challenge.expires_at
        or challenge.attempts >= MAX_RECOVERY_OTP_ATTEMPTS
    ):
        challenge.consumed = True
        raise ApiError(401, "invalid_recovery_otp", "The recovery code is invalid or expired")

    challenge.attempts += 1
    expected = auth_service.otp_digest(challenge.challenge_id, supplied_code)
    if len(supplied_code) != 6 or not supplied_code.isdigit() or not hmac.compare_digest(
        challenge.code_hash, expected
    ):
        if challenge.attempts >= MAX_RECOVERY_OTP_ATTEMPTS:
            challenge.consumed = True
        raise ApiError(401, "invalid_recovery_otp", "The recovery code is invalid or expired")
    challenge.consumed = True


def complete_admin_recovery(
    session: Session,
    *,
    email: str,
    new_password: str,
    challenge: RecoveryOtpChallenge,
    otp_code: str,
) -> str:
    """Verify the new email OTP, then atomically rotate credentials in place."""

    normalized_email, validated_password = _validated_recovery_details(email, new_password)
    if normalized_email != challenge.email:
        raise ApiError(401, "invalid_recovery_otp", "The recovery code is invalid or expired")
    _verify_recovery_otp(challenge, otp_code, now=datetime.now(UTC))
    password_hash = hash_password(validated_password)
    now = datetime.now(UTC)

    try:
        with session.begin():
            admins = session.scalars(
                select(Admin)
                .where(Admin.is_active.is_(True))
                .with_for_update()
            ).all()
            if len(admins) != 1:
                raise ApiError(
                    409,
                    "admin_recovery_unavailable",
                    "Recovery requires exactly one active administrator",
                )
            admin = admins[0]
            if admin.recovery_completed_at is not None:
                raise ApiError(
                    409,
                    "admin_recovery_used",
                    "Administrator recovery has already been completed",
                )

            email_in_use = session.scalar(
                select(Admin.id)
                .where(Admin.email == normalized_email, Admin.id != admin.id)
                .limit(1)
            )
            if email_in_use is not None:
                raise ApiError(409, "recovery_email_in_use", "The recovery email is already in use")

            admin.email = normalized_email
            admin.password_hash = password_hash
            admin.password_changed_at = now
            admin.recovery_completed_at = now
            admin.failed_login_attempts = 0
            admin.locked_until = None
            admin.updated_at = now

            session.execute(
                update(AdminSession)
                .where(
                    AdminSession.admin_id == admin.id,
                    AdminSession.revoked_at.is_(None),
                )
                .values(revoked_at=now)
            )
            session.execute(
                update(EmailOtpChallenge)
                .where(
                    EmailOtpChallenge.admin_id == admin.id,
                    EmailOtpChallenge.consumed_at.is_(None),
                )
                .values(consumed_at=now)
            )
            session.execute(
                update(OAuthState)
                .where(
                    OAuthState.admin_id == admin.id,
                    OAuthState.consumed_at.is_(None),
                )
                .values(consumed_at=now)
            )
            session.execute(delete(OAuthIdentity).where(OAuthIdentity.admin_id == admin.id))
            audit_record(
                session,
                "admin.credentials_recovered",
                admin_id=admin.id,
                details={"method": "private_cli", "oauth_identities_revoked": True},
                created_at=now,
            )
            recovered_username = admin.username
    except IntegrityError as exc:
        session.rollback()
        raise ApiError(
            409, "recovery_conflict", "Administrator recovery could not be completed"
        ) from exc

    return recovered_username
