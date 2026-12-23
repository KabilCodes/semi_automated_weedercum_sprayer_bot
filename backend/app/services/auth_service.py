from __future__ import annotations

from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.rate_limit import SlidingWindowRateLimiter
from app.core.rbac import UserRole
from app.core.security import (
    create_access_token,
    dummy_verify,
    generate_opaque_token,
    hash_opaque_token,
    hash_password,
    verify_password,
)
from app.db.base import new_uuid, utc_now
from app.db.models import PasswordResetToken, RefreshToken, User
from app.services.audit_service import record_audit_log
from app.services.email_service import send_password_reset_email


class AuthLimiters:
    def __init__(self) -> None:
        self.reset_from_settings()

    def reset_from_settings(self) -> None:
        settings = get_settings()
        self.login_ip = SlidingWindowRateLimiter(
            settings.login_rate_limit_max_attempts, settings.login_rate_limit_window_seconds
        )
        self.login_email = SlidingWindowRateLimiter(
            settings.login_rate_limit_max_attempts, settings.login_rate_limit_window_seconds
        )
        self.register_ip = SlidingWindowRateLimiter(5, settings.login_rate_limit_window_seconds)
        self.reset_ip = SlidingWindowRateLimiter(5, settings.login_rate_limit_window_seconds)


limiters = AuthLimiters()


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _issue_refresh_token(
    db: Session,
    *,
    user_id: str,
    family_id: str | None = None,
    user_agent: str | None = None,
) -> tuple[RefreshToken, str]:
    settings = get_settings()
    raw_token = generate_opaque_token(48)
    record = RefreshToken(
        id=new_uuid(),
        user_id=user_id,
        token_hash=hash_opaque_token(raw_token),
        family_id=family_id or new_uuid(),
        expires_at=utc_now() + timedelta(days=settings.refresh_token_expire_days),
        user_agent=(user_agent or "")[:255] or None,
    )
    db.add(record)
    return record, raw_token


def register_user(
    db: Session,
    *,
    email: str,
    full_name: str,
    password: str,
    ip_address: str | None,
) -> User:
    allowed, retry_after = limiters.register_ip.check_allowed(ip_address or "unknown")
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many registration attempts. Try again in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )
    limiters.register_ip.record(ip_address or "unknown")

    norm_email = _normalize_email(email)
    existing = db.scalar(select(User).where(User.email == norm_email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with that email address already exists.",
        )

    # Public registration ALWAYS creates a Viewer (least privilege).
    user = User(
        email=norm_email,
        full_name=full_name.strip(),
        password_hash=hash_password(password),
        role=UserRole.VIEWER.value,
        is_active=True,
    )
    db.add(user)
    db.flush()

    record_audit_log(
        db,
        user_id=user.id,
        action="auth.register",
        result="SUCCESS",
        reason="Public registration assigned viewer role",
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(user)
    return user


def login_user(
    db: Session,
    *,
    email: str,
    password: str,
    ip_address: str | None,
    user_agent: str | None,
) -> tuple[User, str, int, str]:
    settings = get_settings()
    norm_email = _normalize_email(email)
    ip_key = ip_address or "unknown"

    ip_ok, ip_retry = limiters.login_ip.check_allowed(ip_key)
    email_ok, email_retry = limiters.login_email.check_allowed(norm_email)
    if not ip_ok or not email_ok:
        retry_after = max(ip_retry, email_retry)
        record_audit_log(
            db,
            action="auth.login",
            result="RATE_LIMITED",
            reason=f"Rate limit exceeded for {norm_email}",
            ip_address=ip_address,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many login attempts. Try again in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )

    user = db.scalar(select(User).where(User.email == norm_email))
    now = utc_now()

    if user is None:
        limiters.login_ip.record(ip_key)
        limiters.login_email.record(norm_email)
        dummy_verify(password)
        record_audit_log(
            db,
            action="auth.login",
            result="FAILED",
            reason="Unknown email",
            ip_address=ip_address,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        record_audit_log(
            db,
            user_id=user.id,
            action="auth.login",
            result="REJECTED",
            reason="Account deactivated",
            ip_address=ip_address,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated. Contact an administrator.",
        )

    if user.locked_until is not None and user.locked_until > now:
        remaining = max(1, int((user.locked_until - now).total_seconds()))
        record_audit_log(
            db,
            user_id=user.id,
            action="auth.login",
            result="LOCKED",
            reason="Account temporarily locked due to repeated failures",
            ip_address=ip_address,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail=f"Account temporarily locked after failed attempts. Try again in {remaining} seconds.",
        )

    valid, needs_rehash = verify_password(password, user.password_hash)
    if not valid:
        limiters.login_ip.record(ip_key)
        limiters.login_email.record(norm_email)
        user.failed_login_count += 1
        reason = "Invalid password"
        if user.failed_login_count >= settings.account_lockout_threshold:
            user.locked_until = now + timedelta(minutes=settings.account_lockout_minutes)
            reason = f"Invalid password; account locked for {settings.account_lockout_minutes} min"
        record_audit_log(
            db,
            user_id=user.id,
            action="auth.login",
            result="FAILED",
            reason=reason,
            ip_address=ip_address,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    # Success
    limiters.login_email.reset(norm_email)
    user.failed_login_count = 0
    user.locked_until = None
    if needs_rehash:
        user.password_hash = hash_password(password)

    access_token, expires_in = create_access_token(user.id, user.role, user.email)
    _, raw_refresh = _issue_refresh_token(db, user_id=user.id, user_agent=user_agent)

    record_audit_log(
        db,
        user_id=user.id,
        action="auth.login",
        result="SUCCESS",
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(user)
    return user, access_token, expires_in, raw_refresh


def rotate_refresh_token(
    db: Session,
    *,
    raw_refresh_token: str,
    ip_address: str | None,
    user_agent: str | None,
) -> tuple[User, str, int, str]:
    token_hash = hash_opaque_token(raw_refresh_token)
    record = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    now = utc_now()

    if record is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token is invalid.",
        )

    if record.revoked_at is not None or record.replaced_by_id is not None:
        # Refresh token reuse detected -> revoke entire token family immediately.
        db.execute(
            update(RefreshToken)
            .where(
                RefreshToken.family_id == record.family_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        record_audit_log(
            db,
            user_id=record.user_id,
            action="auth.refresh_reuse_detected",
            result="REVOKED_FAMILY",
            reason="Revoked refresh token family due to reuse of rotated/revoked token",
            ip_address=ip_address,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh session expired or invalidated. Please sign in again.",
        )

    if record.expires_at <= now:
        record.revoked_at = now
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has expired. Please sign in again.",
        )

    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        record.revoked_at = now
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is no longer active.",
        )

    new_record, new_raw_refresh = _issue_refresh_token(
        db,
        user_id=user.id,
        family_id=record.family_id,
        user_agent=user_agent,
    )
    record.revoked_at = now
    record.replaced_by_id = new_record.id

    access_token, expires_in = create_access_token(user.id, user.role, user.email)
    db.commit()
    return user, access_token, expires_in, new_raw_refresh


def logout_session(
    db: Session,
    *,
    raw_refresh_token: str | None,
    user_id: str | None,
    ip_address: str | None,
) -> None:
    now = utc_now()
    if raw_refresh_token:
        record = db.scalar(
            select(RefreshToken).where(RefreshToken.token_hash == hash_opaque_token(raw_refresh_token))
        )
        if record is not None:
            user_id = user_id or record.user_id
            db.execute(
                update(RefreshToken)
                .where(
                    RefreshToken.family_id == record.family_id,
                    RefreshToken.revoked_at.is_(None),
                )
                .values(revoked_at=now)
            )
    record_audit_log(
        db,
        user_id=user_id,
        action="auth.logout",
        result="SUCCESS",
        ip_address=ip_address,
    )
    db.commit()


def request_password_reset(
    db: Session,
    *,
    email: str,
    ip_address: str | None,
) -> bool:
    """Create a single-use expiring reset token if account exists.

    Returns dev_console_delivery flag without revealing whether the email exists.
    """
    settings = get_settings()
    allowed, retry_after = limiters.reset_ip.check_allowed(ip_address or "unknown")
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many password reset requests. Try again in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )
    limiters.reset_ip.record(ip_address or "unknown")

    norm_email = _normalize_email(email)
    user = db.scalar(select(User).where(User.email == norm_email))
    dev_console_mode = not settings.smtp_configured

    if user is not None and user.is_active:
        now = utc_now()
        # Invalidate any prior unused reset tokens for this user.
        db.execute(
            update(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.used_at.is_(None),
            )
            .values(used_at=now)
        )
        raw_token = generate_opaque_token(36)
        reset_record = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_opaque_token(raw_token),
            expires_at=now + timedelta(minutes=settings.password_reset_expire_minutes),
        )
        db.add(reset_record)
        record_audit_log(
            db,
            user_id=user.id,
            action="auth.password_reset_requested",
            result="ISSUED",
            reason="Console delivery (SMTP unset)" if dev_console_mode else "SMTP delivery",
            ip_address=ip_address,
        )
        db.commit()
        send_password_reset_email(user.email, raw_token)
    else:
        record_audit_log(
            db,
            action="auth.password_reset_requested",
            result="NO_OP",
            reason="Email not found or inactive (neutral response returned)",
            ip_address=ip_address,
        )
        db.commit()

    return dev_console_mode


def confirm_password_reset(
    db: Session,
    *,
    raw_token: str,
    new_password: str,
    ip_address: str | None,
) -> None:
    now = utc_now()
    token_hash = hash_opaque_token(raw_token)
    record = db.scalar(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
    )
    if record is None or record.used_at is not None or record.expires_at <= now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reset token is invalid, expired, or has already been used.",
        )

    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account is no longer active.",
        )

    record.used_at = now
    user.password_hash = hash_password(new_password)
    user.failed_login_count = 0
    user.locked_until = None

    # Revoke all active refresh tokens on password reset.
    db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.user_id == user.id,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )
    record_audit_log(
        db,
        user_id=user.id,
        action="auth.password_reset_completed",
        result="SUCCESS",
        reason="Password updated and all sessions revoked",
        ip_address=ip_address,
    )
    db.commit()
