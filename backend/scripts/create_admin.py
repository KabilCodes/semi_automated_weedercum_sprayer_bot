"""Create the first AgriGuardian administrator account without hardcoded default passwords.

Usage (from backend/):
  python -m scripts.create_admin
Or non-interactively via environment variables:
  AG_ADMIN_EMAIL=... AG_ADMIN_NAME="..." AG_ADMIN_PASSWORD="..." python -m scripts.create_admin
"""
from __future__ import annotations

import getpass
import os
import sys

from sqlalchemy import select

from app.core.rbac import UserRole
from app.core.security import hash_password
from app.db.models import User
from app.db.session import get_session_factory, init_engine
from app.services.audit_service import record_audit_log
from app.services.bootstrap import ensure_default_robot


def main() -> int:
    email = os.environ.get("AG_ADMIN_EMAIL", "").strip().lower()
    full_name = os.environ.get("AG_ADMIN_NAME", "").strip()
    password = os.environ.get("AG_ADMIN_PASSWORD", "")

    if not email:
        email = input("Admin email: ").strip().lower()
    if "@" not in email:
        print("Error: A valid email address is required.", file=sys.stderr)
        return 1

    if not full_name:
        full_name = input("Admin full name: ").strip()
    if len(full_name) < 2:
        print("Error: Full name must be at least 2 characters.", file=sys.stderr)
        return 1

    if not password:
        password = getpass.getpass("Admin password (min 10 characters): ")
        confirm = getpass.getpass("Confirm admin password: ")
        if password != confirm:
            print("Error: Passwords do not match.", file=sys.stderr)
            return 1

    if len(password) < 10:
        print("Error: Password must be at least 10 characters.", file=sys.stderr)
        return 1

    init_engine()
    session_factory = get_session_factory()
    db = session_factory()
    try:
        ensure_default_robot(db)
        existing = db.scalar(select(User).where(User.email == email))
        if existing is not None:
            print(f"Error: Account '{email}' already exists (role: {existing.role}).", file=sys.stderr)
            return 1

        admin = User(
            email=email,
            full_name=full_name,
            password_hash=hash_password(password),
            role=UserRole.ADMIN.value,
            is_active=True,
        )
        db.add(admin)
        db.flush()
        record_audit_log(
            db,
            user_id=admin.id,
            action="admin.bootstrap_created",
            result="SUCCESS",
            reason="Initial administrator created via scripts.create_admin",
        )
        db.commit()
        print(f"Created administrator account: {admin.email} (id={admin.id})")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
