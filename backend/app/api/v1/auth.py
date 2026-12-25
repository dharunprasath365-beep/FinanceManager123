"""Administrator authentication endpoints."""

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.api.deps import SESSION_COOKIE, client_ip, get_current_admin, get_current_session
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import ApiError
from app.core.security import tokens_equal
from app.models.admin import Admin, AdminSession
from app.schemas.auth import (
    AdminOut,
    LoginRequest,
    LoginResponse,
    OAuthLinkResponse,
    OtpChallengeResponse,
    OtpVerifyRequest,
    PasswordChangeRequest,
)
from app.services import auth_service, oauth_service

router = APIRouter(prefix="/auth", tags=["authentication"])
settings = get_settings()
SESSION_MAX_AGE = settings.session_ttl_hours * 3600


def _set_auth_cookies(response: Response, token: str, csrf: str) -> None:
    common = dict(
        max_age=SESSION_MAX_AGE,
        path="/",
        secure=settings.cookie_secure,
        samesite="lax",
    )
    response.set_cookie(SESSION_COOKIE, token, httponly=True, **common)
    response.set_cookie("fm_csrf", csrf, httponly=False, **common)


def _clear_auth_cookies(response: Response) -> None:
    for name in (SESSION_COOKIE, "fm_csrf"):
        response.delete_cookie(name, path="/")


@router.post("/login", response_model=OtpChallengeResponse, summary="Begin administrator sign-in")
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> OtpChallengeResponse:
    challenge = auth_service.authenticate_password(
        db,
        email=str(payload.email),
        password=payload.password,
        ip_address=client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    return OtpChallengeResponse(
        challenge_id=challenge.challenge_id,
        email=challenge.email,
        expires_at=challenge.expires_at,
    )


@router.post(
    "/login/verify",
    response_model=LoginResponse,
    summary="Verify email code and complete sign-in",
)
def verify_login(
    payload: OtpVerifyRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> LoginResponse:
    result = auth_service.verify_email_otp(
        db,
        challenge_id=payload.challenge_id,
        code=payload.code,
        ip_address=client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    _set_auth_cookies(response, result.session_token, result.csrf_token)
    return LoginResponse(
        admin=AdminOut.model_validate(result.admin),
        csrf_token=result.csrf_token,
        expires_at=result.expires_at,
    )


@router.get("/oauth/{provider}/authorize", include_in_schema=False)
def authorize_oauth(
    provider: str,
    db: Session = Depends(get_db),
) -> RedirectResponse:
    state, authorization_url = oauth_service.authorization_url(db, provider)
    response = RedirectResponse(authorization_url, status_code=302)
    response.set_cookie(
        "fm_oauth_state",
        state,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=600,
        path=f"{settings.api_v1_prefix}/auth/oauth",
    )
    return response


@router.post(
    "/oauth/{provider}/link",
    response_model=OAuthLinkResponse,
    summary="Link a provider identity to the signed-in administrator",
)
def begin_oauth_link(
    provider: str,
    session_row: AdminSession = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> OAuthLinkResponse:
    state, authorization_url = oauth_service.linking_url(db, provider, session_row)
    return OAuthLinkResponse(authorization_url=authorization_url)


@router.get("/oauth/{provider}/callback", include_in_schema=False)
def oauth_callback(
    provider: str,
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    db: Session = Depends(get_db),
) -> RedirectResponse:
    if error or not code or not state:
        raise ApiError(400, "oauth_failed", "Provider sign-in was not completed")
    cookie_state = request.cookies.get("fm_oauth_state")
    if not cookie_state or not tokens_equal(state, cookie_state):
        raise ApiError(400, "oauth_state_invalid", "The sign-in request is invalid")
    oauth_state = oauth_service.consume_oauth_state(db, provider=provider, raw_state=state)
    subject, email = oauth_service.provider_identity(provider, code)

    if oauth_state.purpose == "link":
        current_session = auth_service.resolve_session(
            db, request.cookies.get(SESSION_COOKIE)
        )
        if (
            current_session is None
            or current_session.id != oauth_state.session_id
            or current_session.admin_id != oauth_state.admin_id
        ):
            raise ApiError(401, "unauthorized", "Sign in again before linking an identity")
        oauth_service.link_identity(
            db,
            admin_id=current_session.admin_id,
            provider=provider,
            subject=subject,
            email=email,
        )
        redirect = RedirectResponse(
            f"{settings.frontend_url.rstrip('/')}/settings?oauth_link=success",
            status_code=303,
        )
    elif oauth_state.purpose == "login":
        result = oauth_service.complete_login(
            db,
            provider=provider,
            subject=subject,
            ip_address=client_ip(request),
            user_agent=request.headers.get("user-agent"),
        )
        redirect = RedirectResponse(
            f"{settings.frontend_url.rstrip('/')}/dashboard",
            status_code=303,
        )
        _set_auth_cookies(redirect, result.session_token, result.csrf_token)
    else:
        raise ApiError(400, "oauth_state_invalid", "The sign-in request is invalid")

    redirect.delete_cookie(
        "fm_oauth_state",
        path=f"{settings.api_v1_prefix}/auth/oauth",
        secure=settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )
    return redirect


@router.get("/oauth/identities", summary="List linked sign-in providers")
def linked_identities(
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> list[dict[str, str | None]]:
    return [
        {"provider": identity.provider, "email": identity.email}
        for identity in oauth_service.list_identities(db, admin.id)
    ]


@router.delete("/oauth/{provider}/link", status_code=204, summary="Unlink a sign-in provider")
def unlink_oauth(
    provider: str,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> None:
    oauth_service.unlink_identity(db, admin.id, provider)


@router.get("/me", response_model=AdminOut, summary="Current administrator")
def me(admin: Admin = Depends(get_current_admin)) -> AdminOut:
    return AdminOut.model_validate(admin)


@router.post("/logout", status_code=204, summary="End the current session")
def logout(
    request: Request,
    response: Response,
    session_row: AdminSession = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> None:
    auth_service.logout(
        db,
        session_row,
        ip_address=client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    _clear_auth_cookies(response)


@router.post("/change-password", status_code=204, summary="Change administrator password")
def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    session_row: AdminSession = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> None:
    auth_service.change_password(
        db,
        session_row,
        current_password=payload.current_password,
        new_password=payload.new_password,
        ip_address=client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
