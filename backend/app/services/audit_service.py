from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.db.models import AuditLog


def record_audit_log(
    db: Session,
    *,
    action: str,
    result: str,
    user_id: str | None = None,
    robot_id: str | None = None,
    source: str | None = None,
    command_id: str | None = None,
    reason: str | None = None,
    ip_address: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditLog:
    entry = AuditLog(
        user_id=user_id,
        robot_id=robot_id,
        source=source,
        action=action,
        command_id=command_id,
        result=result,
        reason=reason,
        ip_address=ip_address,
        metadata_json=metadata,
    )
    db.add(entry)
    return entry
