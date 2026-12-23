from __future__ import annotations

import logging
import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

_REPO_ROOT = Path(__file__).resolve().parents[2]
_BACKEND_DIR = Path(__file__).resolve().parents[1]
_WEAK_SECRET_MARKERS = ("change_me", "secret", "default", "placeholder", "example")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(_REPO_ROOT / ".env", _BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    agriguardian_env: Literal["development", "testing", "production"] = "development"
    agriguardian_mode: Literal["demo", "hardware"] = "demo"
    default_robot_id: str = "agri-01"

    database_url: str = f"sqlite:///{(_BACKEND_DIR / 'data' / 'agriguardian.db').as_posix()}"

    jwt_secret_key: str = ""
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=15, ge=1, le=120)
    refresh_token_expire_days: int = Field(default=7, ge=1, le=90)
    password_reset_expire_minutes: int = Field(default=30, ge=5, le=120)

    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    cookie_refresh_name: str = "ag_refresh_token"

    cors_allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    login_rate_limit_max_attempts: int = Field(default=10, ge=1)
    login_rate_limit_window_seconds: int = Field(default=300, ge=10)
    account_lockout_threshold: int = Field(default=5, ge=2)
    account_lockout_minutes: int = Field(default=15, ge=1)

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = "noreply@agriguardian.local"
    smtp_use_tls: bool = True

    frontend_base_url: str = "http://localhost:5173"

    mqtt_host: str = "127.0.0.1"
    mqtt_port: int = 1883
    mqtt_username: str = "backend_gw"
    mqtt_password: str = ""
    mqtt_use_tls: bool = False
    mqtt_ca_cert_path: str = ""

    ai_camera_mjpeg_url: str = ""
    ai_camera_auth_token: str = ""

    telemetry_stale_seconds: float = 2.0
    ai_stale_seconds: float = 5.0
    heartbeat_timeout_ms: int = 600
    telemetry_retention_days: int = 30

    hw_gps_enabled: bool = False
    hw_bms_enabled: bool = False
    hw_solar_current_enabled: bool = False
    hw_pump_feedback_enabled: bool = False
    hw_weeder_current_enabled: bool = False
    hw_spray_pwm_enabled: bool = False

    @field_validator("database_url")
    @classmethod
    def resolve_relative_sqlite_path(cls, value: str) -> str:
        prefix = "sqlite:///./"
        if value.startswith(prefix):
            rel = value[len(prefix) :]
            abs_path = (_BACKEND_DIR / rel).resolve()
            return f"sqlite:///{abs_path.as_posix()}"
        return value

    @model_validator(mode="after")
    def validate_jwt_secret(self) -> Settings:
        raw = self.jwt_secret_key.strip()
        is_weak = len(raw) < 32 or any(marker in raw.lower() for marker in _WEAK_SECRET_MARKERS)
        if self.agriguardian_env == "production" and is_weak:
            raise ValueError(
                "JWT_SECRET_KEY must be set to a random value of at least 32 characters in production."
            )
        if is_weak:
            self.jwt_secret_key = secrets.token_urlsafe(48)
            if self.agriguardian_env == "development":
                logger.warning(
                    "JWT_SECRET_KEY not configured (or placeholder). Generated an ephemeral dev secret; "
                    "sessions will reset on server restart. Set JWT_SECRET_KEY in .env for persistence."
                )
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        return [item.strip() for item in self.cors_allowed_origins.split(",") if item.strip()]

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host.strip())

    @property
    def default_hardware_profile(self) -> dict[str, bool]:
        return {
            "gps_enabled": self.hw_gps_enabled,
            "bms_enabled": self.hw_bms_enabled,
            "solar_current_enabled": self.hw_solar_current_enabled,
            "pump_feedback_enabled": self.hw_pump_feedback_enabled,
            "weeder_current_enabled": self.hw_weeder_current_enabled,
            "spray_pwm_enabled": self.hw_spray_pwm_enabled,
        }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
