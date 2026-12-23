from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user
from app.config import get_settings
from app.db.models import User
from app.db.session import get_db
from app.schemas.auth import (
    AuthResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    ResetPasswordRequest,
    UserSummary,
)
from app.services.auth_service import (
    confirm_password_reset,
    login_user,
    logout_session,
    register_user,
    request_password_reset,
    rotate_refresh_token,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_refresh_cookie(response: Response, raw_refresh: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.cookie_refresh_name,
        value=raw_refresh,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=settings.refresh_token_expire_days * 86400,
        path="/api/v1/auth",
    )


def _clear_refresh_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        key=settings.cookie_refresh_name,
        path="/api/v1/auth",
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
    )


def _is_mobile_client(x_client_type: str | None) -> bool:
    return (x_client_type or "").strip().lower() == "mobile"


@router.post("/register", response_model=UserSummary, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> UserSummary:
    user = register_user(
        db,
        email=payload.email,
        full_name=payload.full_name,
        password=payload.password,
        ip_address=get_client_ip(request),
    )
    return UserSummary.model_validate(user)


@router.post("/login", response_model=AuthResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    x_client_type: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> AuthResponse:
    user, access_token, expires_in, raw_refresh = login_user(
        db,
        email=payload.email,
        password=payload.password,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    mobile = _is_mobile_client(x_client_type)
    if not mobile:
        _set_refresh_cookie(response, raw_refresh)
    return AuthResponse(
        access_token=access_token,
        expires_in=expires_in,
        user=UserSummary.model_validate(user),
        refresh_token=raw_refresh if mobile else None,
    )


@router.post("/refresh", response_model=AuthResponse)
def refresh(
    request: Request,
    response: Response,
    x_client_type: str | None = Header(default=None),
    x_refresh_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> AuthResponse:
    settings = get_settings()
    mobile = _is_mobile_client(x_client_type)
    raw_refresh = x_refresh_token if mobile else request.cookies.get(settings.cookie_refresh_name)
    if not raw_refresh:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing refresh token.",
        )

    try:
        user, access_token, expires_in, new_refresh = rotate_refresh_token(
            db,
            raw_refresh_token=raw_refresh,
            ip_address=get_client_ip(request),
            user_agent=request.headers.get("user-agent"),
        )
    except HTTPException:
        if not mobile:
            _clear_refresh_cookie(response)
        raise

    if not mobile:
        _set_refresh_cookie(response, new_refresh)
    return AuthResponse(
        access_token=access_token,
        expires_in=expires_in,
        user=UserSummary.model_validate(user),
        refresh_token=new_refresh if mobile else None,
    )


@router.post("/logout", response_model=MessageResponse)
def logout(
    request: Request,
    response: Response,
    x_client_type: str | None = Header(default=None),
    x_refresh_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> MessageResponse:
    settings = get_settings()
    mobile = _is_mobile_client(x_client_type)
    raw_refresh = x_refresh_token if mobile else request.cookies.get(settings.cookie_refresh_name)
    logout_session(
        db,
        raw_refresh_token=raw_refresh,
        user_id=None,
        ip_address=get_client_ip(request),
    )
    _clear_refresh_cookie(response)
    return MessageResponse(message="Signed out successfully.")


@router.get("/me", response_model=UserSummary)
def me(current_user: User = Depends(get_current_user)) -> UserSummary:
    return UserSummary.model_validate(current_user)


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> ForgotPasswordResponse:
    dev_console = request_password_reset(
        db,
        email=payload.email,
        ip_address=get_client_ip(request),
    )
    message = (
        "If an active account matches that email, a single-use password reset link has been "
        "generated."
    )
    if dev_console:
        message += " Development mode: SMTP is not configured, so the reset link was printed to the server console."
    return ForgotPasswordResponse(message=message, dev_console_delivery=dev_console)


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    confirm_password_reset(
        db,
        raw_token=payload.token,
        new_password=payload.new_password,
        ip_address=get_client_ip(request),
    )
    return MessageResponse(message="Password has been reset. You can now sign in with your new password.")
