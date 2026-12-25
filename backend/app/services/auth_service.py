"""Administrator authentication, session lifecycle and password changes."""

import hashlib
import hmac
import logging
import secrets
import smtplib
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from typing import Literal

from pydantic import ValidationError
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.rate_limit import MemoryRateLimiter
from app.core.security import (
    generate_csrf_token,
    generate_session_token,
    hash_password,
    hash_token,
    needs_rehash,
    tokens_equal,
    verify_password,
)
from app.models.admin import Admin, AdminSession
from app.models.auth_identity import EmailOtpChallenge
from app.schemas.auth import FirstAdminRegistrationRequest
from app.utils.id_generator import new_uuid

settings = get_settings()
logger = logging.getLogger(__name__)

# Failed logins are tracked per (IP, username). Cleared on success and in tests.
login_limiter = MemoryRateLimiter(
    limit=settings.login_max_attempts,
    window_seconds=settings.login_lockout_minutes * 60,
)
otp_limiter = MemoryRateLimiter(limit=5, window_seconds=settings.otp_ttl_minutes * 60)


@dataclass
class LoginResult:
    admin: Admin
    session_token: str
    csrf_token: str
    expires_at: datetime


@dataclass
class OtpChallengeResult:
    challenge_id: str
    email: str
    expires_at: datetime


def _utc(value: datetime) -> datetime:
    """Normalise datetimes read from drivers that drop timezone info."""

    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def bootstrap_admin(
    session: Session,
    *,
    username: str,
    email: str,
    password: str,
    full_name: str,
) -> Admin:
    """Create the first (and normally only) administrator. Refuses to overwrite."""

    if not registration_available(session):
        raise ApiError(409, "admin_exists", "An administrator already exists")
    try:
        payload = FirstAdminRegistrationRequest(
            username=username,
            email=email,
            full_name=full_name,
            password=password,
        )
    except ValidationError as exc:
        raise ApiError(
            422, "invalid_admin_setup", "Administrator setup details are invalid"
        ) from exc

    now = datetime.now(UTC)
    admin = Admin(
        id=new_uuid(),
        username=payload.username,
        email=str(payload.email).lower(),
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        is_active=True,
        registration_claimed=True,
        failed_login_attempts=0,
        password_changed_at=now,
        created_at=now,
        updated_at=now,
    )
    session.add(admin)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise ApiError(409, "admin_exists", "An administrator already exists") from exc
    return admin


def registration_available(session: Session) -> bool:
    """Return whether the one-time first-administrator setup is still open."""

    return session.scalar(select(Admin.id).limit(1)) is None


def otp_digest(challenge_id: str, code: str) -> str:
    message = f"finance-manager-email-otp:{challenge_id}:{code}".encode()
    return hmac.new(settings.secret_key.encode("utf-8"), message, hashlib.sha256).hexdigest()


def send_email_otp(
    email: str,
    code: str,
    *,
    purpose: Literal["sign-in", "recovery"] = "sign-in",
    ttl_minutes: int | None = None,
) -> None:
    if not settings.smtp_host or not settings.smtp_from_email:
        raise ApiError(503, "email_unavailable", "Email verification is not configured")

    lifetime = ttl_minutes or settings.otp_ttl_minutes
    is_recovery = purpose == "recovery"
    message = EmailMessage()
    message["Subject"] = (
        "Your FinanceManager administrator recovery code"
        if is_recovery
        else "Your FinanceManager sign-in code"
    )
    message["From"] = settings.smtp_from_email
    message["To"] = email
    action = "administrator recovery" if is_recovery else "sign-in"
    message.set_content(
        f"Your FinanceManager {action} code is {code}. "
        f"It expires in {lifetime} minutes. "
        f"If you did not request this {action}, ignore this email."
    )

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            if settings.smtp_starttls:
                smtp.starttls()
            if settings.smtp_username:
                smtp.login(settings.smtp_username, settings.smtp_password)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        logger.error("Email OTP delivery failed (%s)", type(exc).__name__)
        raise ApiError(503, "email_unavailable", "Could not deliver the sign-in code") from exc


def authenticate_password(
    session: Session,
    *,
    email: str,
    password: str,
    ip_address: str | None,
    user_agent: str | None,
) -> OtpChallengeResult:
    """Verify the password and send an email OTP; no session exists yet."""

    from app.services.audit_service import record as audit_record

    normalized_email = email.strip().lower()
    rate_key = f"{ip_address or 'unknown'}:{normalized_email}"
    allowed, retry_after = login_limiter.hit(rate_key)
    if not allowed:
        raise ApiError(
            429,
            "rate_limited",
            "Too many login attempts. Please try again later.",
            {"retry_after": retry_after},
        )

    admin = session.scalar(select(Admin).where(Admin.email == normalized_email))
    now = datetime.now(UTC)
    invalid = (
        admin is None
        or not admin.is_active
        or not verify_password(admin.password_hash, password)
    )
    locked = admin is not None and admin.locked_until and _utc(admin.locked_until) > now
    if locked:
        invalid = True

    if invalid:
        if admin is not None:
            admin.failed_login_attempts += 1
            if admin.failed_login_attempts >= settings.login_max_attempts:
                admin.locked_until = now + timedelta(minutes=settings.login_lockout_minutes)
            session.add(admin)
        audit_record(
            session,
            "admin.login_failed",
            admin_id=admin.id if admin else None,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"reason": "invalid_credentials"},
            created_at=now,
        )
        session.commit()
        raise ApiError(401, "invalid_credentials", "Invalid email or password")

    login_limiter.clear(rate_key)
    admin.failed_login_attempts = 0
    admin.locked_until = None
    admin.updated_at = now
    if needs_rehash(admin.password_hash):
        admin.password_hash = hash_password(password)

    session.execute(
        update(EmailOtpChallenge)
        .where(
            EmailOtpChallenge.admin_id == admin.id,
            EmailOtpChallenge.consumed_at.is_(None),
        )
        .values(consumed_at=now)
    )
    challenge_id = new_uuid()
    code = f"{secrets.randbelow(1_000_000):06d}"
    expires_at = now + timedelta(minutes=settings.otp_ttl_minutes)
    session.add(
        EmailOtpChallenge(
            id=challenge_id,
            admin_id=admin.id,
            code_hash=otp_digest(challenge_id, code),
            expires_at=expires_at,
            attempts=0,
            created_at=now,
        )
    )
    send_email_otp(admin.email, code)
    audit_record(
        session,
        "admin.login_otp_sent",
        admin_id=admin.id,
        ip_address=ip_address,
        user_agent=user_agent,
        created_at=now,
    )
    session.commit()
    return OtpChallengeResult(challenge_id, admin.email, expires_at)


def verify_email_otp(
    session: Session,
    *,
    challenge_id: str,
    code: str,
    ip_address: str | None,
    user_agent: str | None,
) -> LoginResult:
    """Consume a single-use OTP and create the authenticated session."""

    allowed, retry_after = otp_limiter.hit(challenge_id)
    if not allowed:
        raise ApiError(
            429,
            "rate_limited",
            "Too many verification attempts. Request a new code later.",
            {"retry_after": retry_after},
        )

    challenge = session.scalar(
        select(EmailOtpChallenge)
        .where(EmailOtpChallenge.id == challenge_id)
        .with_for_update()
    )
    now = datetime.now(UTC)
    admin = session.get(Admin, challenge.admin_id) if challenge else None
    invalid = (
        challenge is None
        or challenge.consumed_at is not None
        or _utc(challenge.expires_at) <= now
        or challenge.attempts >= 5
        or admin is None
        or not admin.is_active
    )
    if invalid:
        raise ApiError(401, "invalid_otp", "The sign-in code is invalid or expired")

    expected = otp_digest(challenge.id, code)
    if not hmac.compare_digest(challenge.code_hash, expected):
        challenge.attempts += 1
        if challenge.attempts >= 5:
            challenge.consumed_at = now
        session.add(challenge)
        session.commit()
        raise ApiError(401, "invalid_otp", "The sign-in code is invalid or expired")

    challenge.consumed_at = now
    admin.last_login_at = now
    admin.updated_at = now
    session.add(challenge)
    session.add(admin)
    otp_limiter.clear(challenge_id)
    return _create_session(
        session,
        admin,
        ip_address=ip_address,
        user_agent=user_agent,
        audit_action="admin.login_succeeded",
    )


def _create_session(
    session: Session,
    admin: Admin,
    *,
    ip_address: str | None,
    user_agent: str | None,
    audit_action: str,
) -> LoginResult:
    from app.services.audit_service import record as audit_record

    now = datetime.now(UTC)
    raw_token = generate_session_token()
    raw_csrf = generate_csrf_token()
    expires_at = now + timedelta(hours=settings.session_ttl_hours)
    safe_agent = (user_agent or "")[:512] or None
    safe_ip = (ip_address or "")[:64] or None
    session_row = AdminSession(
        id=new_uuid(),
        admin_id=admin.id,
        token_hash=hash_token(raw_token),
        csrf_token_hash=hash_token(raw_csrf),
        expires_at=expires_at,
        created_at=now,
        last_seen_at=now,
        ip_address=safe_ip,
        user_agent=safe_agent,
    )
    session.add(session_row)
    audit_record(
        session,
        audit_action,
        admin_id=admin.id,
        ip_address=safe_ip,
        user_agent=safe_agent,
        created_at=now,
    )
    session.commit()
    return LoginResult(admin, raw_token, raw_csrf, expires_at)


def resolve_session(session: Session, raw_token: str | None) -> AdminSession | None:
    """Return an active session for the raw cookie token, or None."""

    if not raw_token:
        return None
    row = session.scalar(
        select(AdminSession).where(AdminSession.token_hash == hash_token(raw_token))
    )
    if row is None or row.revoked_at is not None:
        return None
    if _utc(row.expires_at) <= datetime.now(UTC):
        return None
    admin = session.get(Admin, row.admin_id)
    if admin is None or not admin.is_active:
        return None
    row.last_seen_at = datetime.now(UTC)
    session.add(row)
    session.commit()
    return row


def validate_csrf(session_row: AdminSession, supplied_token: str | None) -> bool:
    if not supplied_token:
        return False
    return tokens_equal(session_row.csrf_token_hash, hash_token(supplied_token))


def logout(session: Session, session_row: AdminSession, *, ip_address, user_agent) -> None:
    from app.services.audit_service import record as audit_record

    now = datetime.now(UTC)
    session_row.revoked_at = now
    session.add(session_row)
    audit_record(
        session,
        "admin.logout",
        admin_id=session_row.admin_id,
        ip_address=ip_address,
        user_agent=user_agent,
        created_at=now,
    )
    session.commit()


def change_password(
    session: Session,
    session_row: AdminSession,
    *,
    current_password: str,
    new_password: str,
    ip_address,
    user_agent,
) -> None:
    """Change password and revoke every other active session."""

    from app.services.audit_service import record as audit_record

    admin = session.get(Admin, session_row.admin_id)
    if admin is None or not verify_password(admin.password_hash, current_password):
        raise ApiError(403, "invalid_current_password", "Current password is incorrect")

    now = datetime.now(UTC)
    admin.password_hash = hash_password(new_password)
    admin.password_changed_at = now
    admin.updated_at = now
    session.add(admin)

    others = session.scalars(
        select(AdminSession).where(
            AdminSession.admin_id == admin.id,
            AdminSession.id != session_row.id,
            AdminSession.revoked_at.is_(None),
        )
    ).all()
    for other in others:
        other.revoked_at = now
        session.add(other)

    session.execute(
        update(EmailOtpChallenge)
        .where(
            EmailOtpChallenge.admin_id == admin.id,
            EmailOtpChallenge.consumed_at.is_(None),
        )
        .values(consumed_at=now)
    )
    audit_record(
        session,
        "admin.password_changed",
        admin_id=admin.id,
        ip_address=ip_address,
        user_agent=user_agent,
        created_at=now,
    )
    session.commit()
