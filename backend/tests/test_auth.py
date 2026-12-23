from __future__ import annotations

import re
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_opaque_token
from app.db.base import utc_now
from app.db.models import PasswordResetToken, RefreshToken, User
from app.services.auth_service import limiters


def test_public_register_always_creates_viewer(client: TestClient, db_session: Session) -> None:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "newbie@example.com",
            "full_name": "New Viewer",
            "password": "ValidPassword!99",
            "role": "admin",  # Attempt privilege escalation; must be ignored
        },
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["role"] == "viewer"
    assert body["email"] == "newbie@example.com"

    db_user = db_session.scalar(select(User).where(User.email == "newbie@example.com"))
    assert db_user is not None
    assert db_user.role == "viewer"
    assert db_user.password_hash.startswith("$argon2")

    dup = client.post(
        "/api/v1/auth/register",
        json={"email": "newbie@example.com", "full_name": "Again", "password": "ValidPassword!99"},
    )
    assert dup.status_code == 409


def test_login_refresh_rotation_and_reuse_detection(client: TestClient, make_user) -> None:
    make_user("op@example.com", "OperatorPass!123", "Op User", role="operator")

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "op@example.com", "password": "OperatorPass!123"},
    )
    assert login.status_code == 200
    data = login.json()
    assert data["access_token"]
    assert data["refresh_token"] is None  # Web client uses HttpOnly cookie
    first_cookie = client.cookies.get("ag_refresh_token")
    assert first_cookie

    # /me works with access token
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {data['access_token']}"})
    assert me.status_code == 200
    assert me.json()["role"] == "operator"

    # Rotate refresh token
    refreshed = client.post("/api/v1/auth/refresh")
    assert refreshed.status_code == 200
    second_cookie = client.cookies.get("ag_refresh_token")
    assert second_cookie and second_cookie != first_cookie

    # Reusing the OLD rotated cookie triggers reuse detection and revokes the family
    reuse = client.post(
        "/api/v1/auth/refresh",
        headers={"Cookie": f"ag_refresh_token={first_cookie}"},
    )
    assert reuse.status_code == 401

    # Even the newer cookie from the same family is now revoked
    after_reuse = client.post(
        "/api/v1/auth/refresh",
        headers={"Cookie": f"ag_refresh_token={second_cookie}"},
    )
    assert after_reuse.status_code == 401


def test_mobile_refresh_header_and_logout(client: TestClient, make_user) -> None:
    make_user("mob@example.com", "MobilePass!123", "Mobile Op", role="operator")
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "mob@example.com", "password": "MobilePass!123"},
        headers={"X-Client-Type": "mobile"},
    )
    assert login.status_code == 200
    refresh_token = login.json()["refresh_token"]
    assert refresh_token

    rotated = client.post(
        "/api/v1/auth/refresh",
        headers={"X-Client-Type": "mobile", "X-Refresh-Token": refresh_token},
    )
    assert rotated.status_code == 200
    new_refresh = rotated.json()["refresh_token"]
    assert new_refresh and new_refresh != refresh_token

    logout = client.post(
        "/api/v1/auth/logout",
        headers={"X-Client-Type": "mobile", "X-Refresh-Token": new_refresh},
    )
    assert logout.status_code == 200

    post_logout = client.post(
        "/api/v1/auth/refresh",
        headers={"X-Client-Type": "mobile", "X-Refresh-Token": new_refresh},
    )
    assert post_logout.status_code == 401


def test_account_lockout_and_rate_limit(client: TestClient, make_user) -> None:
    make_user("lock@example.com", "RightPassword!123", "Lock Test", role="viewer")

    # 5 bad passwords lock the account (threshold=5)
    for _ in range(5):
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": "lock@example.com", "password": "WrongPassword"},
        )
        assert resp.status_code == 401

    locked = client.post(
        "/api/v1/auth/login",
        json={"email": "lock@example.com", "password": "RightPassword!123"},
    )
    assert locked.status_code == 423

    # Also test IP rate limit (max 10 attempts per window)
    limiters.reset_from_settings()
    for _ in range(10):
        client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@example.com", "password": "bad"},
        )
    limited = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "bad"},
    )
    assert limited.status_code == 429
    assert "Retry-After" in limited.headers


def test_password_reset_single_use_and_console_delivery(
    client: TestClient,
    db_session: Session,
    make_user,
    capsys: pytest.CaptureFixture[str],
) -> None:
    user = make_user("reset@example.com", "OldPassword!123", "Reset User", role="operator")
    # Establish an active refresh session
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "reset@example.com", "password": "OldPassword!123"},
    )
    assert login.status_code == 200
    old_cookie = client.cookies.get("ag_refresh_token")

    forgot = client.post("/api/v1/auth/forgot-password", json={"email": "reset@example.com"})
    assert forgot.status_code == 200
    body = forgot.json()
    assert body["dev_console_delivery"] is True
    assert "token=" not in body["message"]

    captured = capsys.readouterr().out
    match = re.search(r"reset-password\?token=([^\s]+)", captured)
    assert match is not None, f"Reset URL not printed to console: {captured}"
    raw_token = match.group(1)

    # Confirm reset works once
    reset = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": "BrandNewPassword!456"},
    )
    assert reset.status_code == 200

    # Reusing the same token fails
    reuse = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": "AnotherPassword!789"},
    )
    assert reuse.status_code == 400

    # Previous refresh token family was revoked
    ref = client.post("/api/v1/auth/refresh", headers={"Cookie": f"ag_refresh_token={old_cookie}"})
    assert ref.status_code == 401

    # Old password fails, new password succeeds
    old_login = client.post(
        "/api/v1/auth/login",
        json={"email": "reset@example.com", "password": "OldPassword!123"},
    )
    assert old_login.status_code == 401
    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": "reset@example.com", "password": "BrandNewPassword!456"},
    )
    assert new_login.status_code == 200

    # Expired token rejected
    expired_raw = "expired-token-value-1234567890-abcdef"
    db_session.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_opaque_token(expired_raw),
            expires_at=utc_now() - timedelta(minutes=1),
        )
    )
    db_session.commit()
    exp_resp = client.post(
        "/api/v1/auth/reset-password",
        json={"token": expired_raw, "new_password": "ValidPassword!999"},
    )
    assert exp_resp.status_code == 400
    assert db_session.scalar(select(RefreshToken).where(RefreshToken.revoked_at.is_not(None))) is not None


def test_local_domain_email_login_supported(client: TestClient, make_user) -> None:
    make_user("operator@agriguardian.local", "LocalDomain!123", "LAN Operator", role="operator")
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "operator@agriguardian.local", "password": "LocalDomain!123"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["user"]["email"] == "operator@agriguardian.local"

    bad = client.post(
        "/api/v1/auth/login",
        json={"email": "not-an-email", "password": "LocalDomain!123"},
    )
    assert bad.status_code == 422
