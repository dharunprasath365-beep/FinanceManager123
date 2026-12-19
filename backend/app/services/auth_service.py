"""Administrator authentication, session lifecycle and password changes."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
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
from app.utils.id_generator import new_uuid

settings = get_settings()

# Failed logins are tracked per (IP, username). Cleared on success and in tests.
login_limiter = MemoryRateLimiter(
    limit=settings.login_max_attempts,
    window_seconds=settings.login_lockout_minutes * 60,
)


@dataclass
class LoginResult:
    admin: Admin
    session_token: str
    csrf_token: str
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
    now = datetime.now(UTC)
    admin = Admin(
        id=new_uuid(),
        username=username.strip(),
        email=email.strip().lower(),
        full_name=full_name.strip(),
        password_hash=hash_password(password),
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


def authenticate(
    session: Session,
    *,
    username: str,
    password: str,
    ip_address: str | None,
    user_agent: str | None,
) -> LoginResult:
    """Verify credentials and create a server-side session."""

    from app.services.audit_service import record as audit_record

    rate_key = f"{ip_address or 'unknown'}:{username.strip().lower()}"
    allowed, retry_after = login_limiter.hit(rate_key)
    if not allowed:
        raise ApiError(
            429,
            "rate_limited",
            "Too many login attempts. Please try again later.",
            {"retry_after": retry_after},
        )

    admin = session.scalar(select(Admin).where(Admin.username == username.strip()))
    now = datetime.now(UTC)
    invalid = admin is None or not verify_password(admin.password_hash, password)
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
            details={"username": username.strip()[:64], "reason": "invalid_credentials"},
            created_at=now,
        )
        session.commit()
        raise ApiError(401, "invalid_credentials", "Invalid username or password")

    login_limiter.clear(rate_key)
    admin.failed_login_attempts = 0
    admin.locked_until = None
    admin.last_login_at = now
    admin.updated_at = now
    if needs_rehash(admin.password_hash):
        admin.password_hash = hash_password(password)

    raw_token = generate_session_token()
    raw_csrf = generate_csrf_token()
    expires_at = now + timedelta(hours=settings.session_ttl_hours)
    user_agent = (user_agent or "")[:512]
    ip_address = (ip_address or "")[:64] or None
    session_row = AdminSession(
        id=new_uuid(),
        admin_id=admin.id,
        token_hash=hash_token(raw_token),
        csrf_token_hash=hash_token(raw_csrf),
        expires_at=expires_at,
        created_at=now,
        last_seen_at=now,
        ip_address=ip_address,
        user_agent=user_agent or None,
    )
    session.add(session_row)
    audit_record(
        session,
        "admin.login_succeeded",
        admin_id=admin.id,
        ip_address=ip_address,
        user_agent=user_agent or None,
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

    audit_record(
        session,
        "admin.password_changed",
        admin_id=admin.id,
        ip_address=ip_address,
        user_agent=user_agent,
        created_at=now,
    )
    session.commit()
