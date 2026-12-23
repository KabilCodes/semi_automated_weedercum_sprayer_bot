from __future__ import annotations

import os
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.rbac import UserRole
from app.core.security import hash_password
from app.db.base import Base
from app.db.models import User
from app.db.session import get_session_factory, init_engine
from app.main import create_app
from app.services.auth_service import limiters
from app.services.bootstrap import ensure_default_robot
from app.services.robot_runtime import runtime


@pytest.fixture()
def test_db_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    db_file = tmp_path / "test_agriguardian.db"
    url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("AGRIGUARDIAN_ENV", "testing")
    monkeypatch.setenv("AGRIGUARDIAN_MODE", "demo")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-with-sufficient-entropy-1234567890")
    monkeypatch.setenv("COOKIE_SECURE", "false")
    monkeypatch.setenv("SMTP_HOST", "")
    monkeypatch.setenv("LOGIN_RATE_LIMIT_MAX_ATTEMPTS", "10")
    monkeypatch.setenv("ACCOUNT_LOCKOUT_THRESHOLD", "5")
    get_settings.cache_clear()
    limiters.reset_from_settings()
    runtime.reset_for_tests(mode="demo")
    return url


@pytest.fixture()
def db_session(test_db_url: str) -> Generator[Session, None, None]:
    engine = init_engine(test_db_url)
    Base.metadata.create_all(bind=engine)
    factory = get_session_factory()
    db = factory()
    ensure_default_robot(db)
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def make_user(db_session: Session):
    def _create(
        email: str,
        password: str = "StrongPass!2026",
        full_name: str = "Test User",
        role: str = UserRole.VIEWER.value,
        is_active: bool = True,
    ) -> User:
        user = User(
            email=email.lower(),
            full_name=full_name,
            password_hash=hash_password(password),
            role=role,
            is_active=is_active,
        )
        db_session.add(user)
        db_session.commit()
        db_session.refresh(user)
        return user

    return _create


def auth_headers(client: TestClient, email: str, password: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
