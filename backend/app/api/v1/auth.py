"""Administrator authentication endpoints."""

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import SESSION_COOKIE, client_ip, get_current_admin, get_current_session
from app.core.config import get_settings
from app.core.database import get_db
from app.models.admin import Admin, AdminSession
from app.schemas.auth import (
    AdminOut,
    FirstAdminRegistrationRequest,
    LoginRequest,
    LoginResponse,
    PasswordChangeRequest,
    RegistrationStatus,
)
from app.services import auth_service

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


@router.get(
    "/registration-status",
    response_model=RegistrationStatus,
    summary="Check whether first-administrator setup is available",
)
def registration_status(db: Session = Depends(get_db)) -> RegistrationStatus:
    return RegistrationStatus(available=auth_service.registration_available(db))


@router.post(
    "/register",
    response_model=AdminOut,
    status_code=201,
    summary="Register the first administrator",
)
def register_first_admin(
    payload: FirstAdminRegistrationRequest,
    db: Session = Depends(get_db),
) -> AdminOut:
    admin = auth_service.bootstrap_admin(
        db,
        username=payload.username,
        email=str(payload.email),
        password=payload.password,
        full_name=payload.full_name,
    )
    return AdminOut.model_validate(admin)


@router.post("/login", response_model=LoginResponse, summary="Administrator login")
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> LoginResponse:
    result = auth_service.authenticate(
        db,
        username=payload.username,
        password=payload.password,
        ip_address=client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    _set_auth_cookies(response, result.session_token, result.csrf_token)
    return LoginResponse(
        admin=AdminOut.model_validate(result.admin),
        csrf_token=result.csrf_token,
        expires_at=result.expires_at,
    )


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
