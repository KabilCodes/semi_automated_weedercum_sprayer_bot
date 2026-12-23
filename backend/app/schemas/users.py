from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class UserAdminView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    full_name: str
    role: Literal["admin", "operator", "viewer"]
    is_active: bool
    failed_login_count: int
    locked_until: datetime | None
    created_at: datetime
    updated_at: datetime


class UpdateUserRoleRequest(BaseModel):
    role: Literal["admin", "operator", "viewer"]


class UpdateUserStatusRequest(BaseModel):
    is_active: bool


class AuditLogView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: str | None
    robot_id: str | None
    source: str | None
    action: str
    command_id: str | None
    result: str
    reason: str | None
    ip_address: str | None
    created_at: datetime
