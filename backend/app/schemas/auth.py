from __future__ import annotations

from datetime import datetime
import re
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _validate_email(value: str) -> str:
    cleaned = value.strip().lower()
    if len(cleaned) < 5 or len(cleaned) > 255 or not _EMAIL_RE.match(cleaned):
        raise ValueError("Enter a valid email address (for example, user@college.edu or admin@agriguardian.local).")
    return cleaned


# Allows both public domains and RFC 6762 .local addresses used on offline college LAN setups.
EmailAddress = Annotated[str, AfterValidator(_validate_email)]


class UserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


class RegisterRequest(BaseModel):
    email: EmailAddress
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=10, max_length=128)


class LoginRequest(BaseModel):
    email: EmailAddress
    password: str = Field(min_length=1, max_length=128)


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserSummary
    refresh_token: str | None = Field(
        default=None,
        description="Only populated when X-Client-Type: mobile is requested; web uses HttpOnly cookie.",
    )


class ForgotPasswordRequest(BaseModel):
    email: EmailAddress


class ForgotPasswordResponse(BaseModel):
    message: str
    dev_console_delivery: bool


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=20, max_length=256)
    new_password: str = Field(min_length=10, max_length=128)


class MessageResponse(BaseModel):
    message: str
