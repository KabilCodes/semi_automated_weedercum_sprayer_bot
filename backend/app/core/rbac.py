from __future__ import annotations

from enum import StrEnum


class UserRole(StrEnum):
    ADMIN = "admin"
    OPERATOR = "operator"
    VIEWER = "viewer"


ALL_ROLES = frozenset(r.value for r in UserRole)
CONTROL_ROLES = frozenset({UserRole.ADMIN.value, UserRole.OPERATOR.value})
ADMIN_ROLES = frozenset({UserRole.ADMIN.value})
