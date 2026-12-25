"""OAuth authorization, identity linking, and provider account verification."""

import logging
import secrets
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import httpx
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.security import hash_token
from app.models.admin import Admin, AdminSession
from app.models.auth_identity import OAuthIdentity, OAuthState
from app.utils.id_generator import new_uuid

settings = get_settings()
logger = logging.getLogger(__name__)
OAUTH_STATE_TTL_SECONDS = 600


def _provider_config(provider: str) -> tuple[str, str]:
    if settings.is_production and not settings.frontend_url.startswith("https://"):
        raise ApiError(
            503,
            "oauth_unavailable",
            "The public HTTPS frontend URL is not configured for OAuth",
        )
    if provider == "google":
        client_id, client_secret = settings.google_client_id, settings.google_client_secret
    elif provider == "github":
        client_id, client_secret = settings.github_client_id, settings.github_client_secret
    else:
        raise ApiError(404, "oauth_provider_not_found", "This sign-in provider is not supported")
    if not client_id or not client_secret:
        raise ApiError(503, "oauth_unavailable", "This sign-in provider is not configured")
    return client_id, client_secret


def _callback_uri(provider: str) -> str:
    return (
        f"{settings.frontend_url.rstrip('/')}{settings.api_v1_prefix}"
        f"/auth/oauth/{provider}/callback"
    )


def _authorization_endpoint(provider: str) -> tuple[str, str]:
    if provider == "google":
        return (
            "https://accounts.google.com/o/oauth2/v2/auth",
            "openid email profile",
        )
    return ("https://github.com/login/oauth/authorize", "read:user user:email")


def _new_state(
    session: Session,
    provider: str,
    *,
    purpose: str,
    admin_session: AdminSession | None = None,
) -> tuple[str, str]:
    client_id, _ = _provider_config(provider)
    raw_state = secrets.token_urlsafe(32)
    now = datetime.now(UTC)
    auth_state = OAuthState(
        id=new_uuid(),
        state_hash=hash_token(raw_state),
        provider=provider,
        purpose=purpose,
        admin_id=admin_session.admin_id if admin_session else None,
        session_id=admin_session.id if admin_session else None,
        expires_at=now + timedelta(seconds=OAUTH_STATE_TTL_SECONDS),
        created_at=now,
    )
    session.add(auth_state)
    session.commit()
    endpoint, scope = _authorization_endpoint(provider)
    query = {
        "client_id": client_id,
        "redirect_uri": _callback_uri(provider),
        "response_type": "code",
        "scope": scope,
        "state": raw_state,
    }
    if provider == "google":
        query["access_type"] = "online"
        query["prompt"] = "select_account"
    return raw_state, f"{endpoint}?{urlencode(query)}"


def authorization_url(session: Session, provider: str) -> tuple[str, str]:
    """Create a one-time login state and provider authorization URL."""

    return _new_state(session, provider, purpose="login")


def linking_url(
    session: Session, provider: str, admin_session: AdminSession
) -> tuple[str, str]:
    """Create a browser-bound, one-time state for linking the current admin."""

    return _new_state(
        session,
        provider,
        purpose="link",
        admin_session=admin_session,
    )


def provider_identity(provider: str, code: str) -> tuple[str, str | None]:
    client_id, client_secret = _provider_config(provider)
    redirect_uri = _callback_uri(provider)
    timeout = httpx.Timeout(10.0, connect=5.0)
    try:
        with httpx.Client(timeout=timeout, follow_redirects=False) as client:
            if provider == "google":
                token_response = client.post(
                    "https://oauth2.googleapis.com/token",
                    data={
                        "client_id": client_id,
                        "client_secret": client_secret,
                        "code": code,
                        "grant_type": "authorization_code",
                        "redirect_uri": redirect_uri,
                    },
                )
                token_response.raise_for_status()
                token_data = token_response.json()
                access_token = (
                    token_data.get("access_token") if isinstance(token_data, dict) else None
                )
                if not isinstance(access_token, str):
                    raise ApiError(
                        401, "oauth_failed", "The provider did not return a valid identity"
                    )
                user_response = client.get(
                    "https://openidconnect.googleapis.com/v1/userinfo",
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                user_response.raise_for_status()
                user_data = user_response.json()
                if (
                    not isinstance(user_data, dict)
                    or not isinstance(user_data.get("sub"), str)
                    or user_data.get("email_verified") is not True
                ):
                    raise ApiError(401, "oauth_failed", "The provider identity is not verified")
                email = user_data.get("email")
                return user_data["sub"], email if isinstance(email, str) else None

            token_response = client.post(
                "https://github.com/login/oauth/access_token",
                data={
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "code": code,
                    "redirect_uri": redirect_uri,
                },
                headers={"Accept": "application/json"},
            )
            token_response.raise_for_status()
            token_data = token_response.json()
            access_token = token_data.get("access_token") if isinstance(token_data, dict) else None
            if not isinstance(access_token, str):
                raise ApiError(401, "oauth_failed", "The provider did not return a valid identity")
            headers = {
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/vnd.github+json",
                "User-Agent": "FinanceManager",
            }
            user_response = client.get("https://api.github.com/user", headers=headers)
            user_response.raise_for_status()
            user_data = user_response.json()
            if not isinstance(user_data, dict) or not isinstance(user_data.get("id"), int):
                raise ApiError(401, "oauth_failed", "The provider did not return a valid identity")
            email_response = client.get("https://api.github.com/user/emails", headers=headers)
            user_email = None
            if email_response.is_success:
                email_data = email_response.json()
                if isinstance(email_data, list):
                    primary = next(
                        (
                            item
                            for item in email_data
                            if isinstance(item, dict)
                            and item.get("primary") is True
                            and item.get("verified") is True
                            and isinstance(item.get("email"), str)
                        ),
                        None,
                    )
                    if primary:
                        user_email = primary["email"]
            return str(user_data["id"]), user_email
    except httpx.HTTPError as exc:
        logger.error("OAuth provider request failed (%s)", type(exc).__name__)
        raise ApiError(
            502, "oauth_provider_error", "Could not verify the provider account"
        ) from exc
    except ValueError as exc:
        logger.error("OAuth provider returned invalid data")
        raise ApiError(
            502, "oauth_provider_error", "Could not verify the provider account"
        ) from exc


def consume_oauth_state(
    session: Session,
    *,
    provider: str,
    raw_state: str,
) -> OAuthState:
    state = session.scalar(
        select(OAuthState).where(
            OAuthState.provider == provider,
            OAuthState.state_hash == hash_token(raw_state),
        ).with_for_update()
    )
    now = datetime.now(UTC)
    if (
        state is None
        or state.consumed_at is not None
        or (state.expires_at if state.expires_at.tzinfo else state.expires_at.replace(tzinfo=UTC))
        <= now
    ):
        raise ApiError(400, "oauth_state_invalid", "The sign-in request expired or is invalid")
    state.consumed_at = now
    session.add(state)
    session.commit()
    return state


def complete_login(
    session: Session,
    *,
    provider: str,
    subject: str,
    ip_address: str | None,
    user_agent: str | None,
):
    from app.services.auth_service import _create_session

    identity = session.scalar(
        select(OAuthIdentity).where(
            OAuthIdentity.provider == provider,
            OAuthIdentity.subject == subject,
        )
    )
    admin = session.get(Admin, identity.admin_id) if identity else None
    if admin is None or not admin.is_active:
        raise ApiError(401, "oauth_not_linked", "This provider is not linked to the administrator")
    admin.last_login_at = datetime.now(UTC)
    session.add(admin)
    return _create_session(
        session,
        admin,
        ip_address=ip_address,
        user_agent=user_agent,
        audit_action="admin.oauth_login_succeeded",
    )


def link_identity(
    session: Session,
    *,
    admin_id: str,
    provider: str,
    subject: str,
    email: str | None,
) -> None:
    from app.services.audit_service import record as audit_record

    existing_subject = session.scalar(
        select(OAuthIdentity).where(
            OAuthIdentity.provider == provider,
            OAuthIdentity.subject == subject,
        )
    )
    if existing_subject and existing_subject.admin_id != admin_id:
        raise ApiError(409, "oauth_identity_in_use", "This provider account is linked elsewhere")

    existing_provider = session.scalar(
        select(OAuthIdentity).where(
            OAuthIdentity.provider == provider,
            OAuthIdentity.admin_id == admin_id,
        )
    )
    if existing_provider and existing_provider.subject != subject:
        raise ApiError(
            409, "oauth_provider_already_linked", "A different account is already linked"
        )
    if existing_subject is None:
        existing_subject = OAuthIdentity(
            id=new_uuid(),
            admin_id=admin_id,
            provider=provider,
            subject=subject,
            email=email,
            created_at=datetime.now(UTC),
        )
        session.add(existing_subject)
    else:
        existing_subject.email = email

    audit_record(
        session,
        "admin.oauth_identity_linked",
        admin_id=admin_id,
        details={"provider": provider},
        created_at=datetime.now(UTC),
    )
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise ApiError(
            409, "oauth_identity_in_use", "This provider account is already linked"
        ) from exc


def list_identities(session: Session, admin_id: str) -> list[OAuthIdentity]:
    return list(
        session.scalars(
            select(OAuthIdentity)
            .where(OAuthIdentity.admin_id == admin_id)
            .order_by(OAuthIdentity.provider)
        )
    )


def unlink_identity(session: Session, admin_id: str, provider: str) -> None:
    from app.services.audit_service import record as audit_record

    identity = session.scalar(
        select(OAuthIdentity).where(
            OAuthIdentity.admin_id == admin_id,
            OAuthIdentity.provider == provider,
        )
    )
    if identity is None:
        raise ApiError(404, "oauth_identity_not_found", "No linked identity was found")
    session.delete(identity)
    audit_record(
        session,
        "admin.oauth_identity_unlinked",
        admin_id=admin_id,
        details={"provider": provider},
        created_at=datetime.now(UTC),
    )
    session.commit()
