from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, require_admin
from app.core.rbac import UserRole
from app.db.models import AuditLog, RefreshToken, User
from app.db.session import get_db
from app.schemas.users import (
    AuditLogView,
    UpdateUserRoleRequest,
    UpdateUserStatusRequest,
    UserAdminView,
)
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/users", tags=["users"])


def _active_admin_count(db: Session) -> int:
    return int(
        db.scalar(
            select(func.count(User.id)).where(
                User.role == UserRole.ADMIN.value,
                User.is_active.is_(True),
            )
        )
        or 0
    )


@router.get("", response_model=list[UserAdminView])
def list_users(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[UserAdminView]:
    users = db.scalars(select(User).order_by(User.created_at.asc())).all()
    return [UserAdminView.model_validate(u) for u in users]


@router.patch("/{user_id}/role", response_model=UserAdminView)
def update_user_role(
    user_id: str,
    payload: UpdateUserRoleRequest,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> UserAdminView:
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if target.role == UserRole.ADMIN.value and payload.role != UserRole.ADMIN.value:
        if _active_admin_count(db) <= 1 and target.is_active:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot demote the last active administrator.",
            )

    old_role = target.role
    target.role = payload.role
    record_audit_log(
        db,
        user_id=admin.id,
        action="users.role_updated",
        result="SUCCESS",
        reason=f"Changed {target.email} role from {old_role} to {payload.role}",
        ip_address=get_client_ip(request),
        metadata={"target_user_id": target.id, "old_role": old_role, "new_role": payload.role},
    )
    db.commit()
    db.refresh(target)
    return UserAdminView.model_validate(target)


@router.patch("/{user_id}/status", response_model=UserAdminView)
def update_user_status(
    user_id: str,
    payload: UpdateUserStatusRequest,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> UserAdminView:
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if target.id == admin.id and not payload.is_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Administrators cannot deactivate their own active account.",
        )

    if target.role == UserRole.ADMIN.value and target.is_active and not payload.is_active:
        if _active_admin_count(db) <= 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot deactivate the last active administrator.",
            )

    target.is_active = payload.is_active
    if not payload.is_active:
        now = datetime.now(timezone.utc)
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == target.id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
    else:
        target.failed_login_count = 0
        target.locked_until = None

    record_audit_log(
        db,
        user_id=admin.id,
        action="users.status_updated",
        result="SUCCESS",
        reason=f"Set {target.email} active={payload.is_active}",
        ip_address=get_client_ip(request),
        metadata={"target_user_id": target.id, "is_active": payload.is_active},
    )
    db.commit()
    db.refresh(target)
    return UserAdminView.model_validate(target)


@router.get("/audit-logs", response_model=list[AuditLogView])
def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[AuditLogView]:
    entries = db.scalars(
        select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit)
    ).all()
    return [AuditLogView.model_validate(e) for e in entries]
