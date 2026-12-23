from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, UTCDateTime, new_uuid, utc_now

_BIGINT_PK = BigInteger().with_variant(Integer, "sqlite")

DATA_SOURCE_CHECK = "source IN ('simulated', 'hardware')"
USER_ROLE_CHECK = "role IN ('admin', 'operator', 'viewer')"
ROBOT_MODE_CHECK = "robot_mode IN ('IDLE', 'MANUAL', 'AUTO', 'ESTOPPED', 'FAULT')"
COMMAND_LIFECYCLE_CHECK = (
    "lifecycle IN ('PENDING', 'ACCEPTED', 'COMPLETED', 'REJECTED', 'FAILED', 'TIMED_OUT')"
)
ALERT_SEVERITY_CHECK = "severity IN ('info', 'warning', 'critical')"
DETECTION_CATEGORY_CHECK = "category IN ('weed', 'crop', 'person', 'animal', 'other')"
CONTROL_MODE_CHECK = "control_mode IN ('manual', 'auto')"
OPERATING_MODE_CHECK = "operating_mode_config IN ('demo', 'hardware')"


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint(USER_ROLE_CHECK, name="ck_users_role"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="viewer")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    failed_login_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, nullable=False, default=utc_now, onupdate=utc_now
    )

    refresh_tokens: Mapped[list[RefreshToken]] = relationship(back_populates="user")
    reset_tokens: Mapped[list[PasswordResetToken]] = relationship(back_populates="user")


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    __table_args__ = (
        Index("ix_refresh_tokens_user_family", "user_id", "family_id"),
        Index("ix_refresh_tokens_expires_at", "expires_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    family_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    replaced_by_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    user_agent: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)

    user: Mapped[User] = relationship(back_populates="refresh_tokens")


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"
    __table_args__ = (
        Index("ix_password_reset_tokens_user_id", "user_id"),
        Index("ix_password_reset_tokens_expires_at", "expires_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)

    user: Mapped[User] = relationship(back_populates="reset_tokens")


class Robot(Base):
    __tablename__ = "robots"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    hardware_profile: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    esp32_fw_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ai_service_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)

    settings: Mapped[RobotSettings | None] = relationship(
        back_populates="robot", uselist=False, cascade="all, delete-orphan"
    )


class RobotSettings(Base):
    __tablename__ = "robot_settings"
    __table_args__ = (
        CheckConstraint(OPERATING_MODE_CHECK, name="ck_robot_settings_mode"),
        CheckConstraint("clearance_min_mm >= 300 AND clearance_min_mm < clearance_max_mm", name="ck_clearance_min"),
        CheckConstraint("clearance_max_mm <= 450", name="ck_clearance_max"),
        CheckConstraint("low_battery_pct > critical_battery_pct", name="ck_battery_thresholds"),
    )

    robot_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("robots.id", ondelete="CASCADE"), primary_key=True
    )
    operating_mode_config: Mapped[str] = mapped_column(String(20), nullable=False, default="demo")
    low_battery_pct: Mapped[float] = mapped_column(Float, nullable=False, default=30.0)
    critical_battery_pct: Mapped[float] = mapped_column(Float, nullable=False, default=15.0)
    low_tank_pct: Mapped[float] = mapped_column(Float, nullable=False, default=15.0)
    obstacle_stop_cm: Mapped[float] = mapped_column(Float, nullable=False, default=60.0)
    max_tilt_deg: Mapped[float] = mapped_column(Float, nullable=False, default=18.0)
    max_spray_run_s: Mapped[int] = mapped_column(Integer, nullable=False, default=120)
    clearance_min_mm: Mapped[float] = mapped_column(Float, nullable=False, default=300.0)
    clearance_max_mm: Mapped[float] = mapped_column(Float, nullable=False, default=450.0)
    clearance_tolerance_mm: Mapped[float] = mapped_column(Float, nullable=False, default=15.0)
    detection_conf_threshold: Mapped[float] = mapped_column(Float, nullable=False, default=0.55)
    telemetry_retention_days: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    updated_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, nullable=False, default=utc_now, onupdate=utc_now
    )

    robot: Mapped[Robot] = relationship(back_populates="settings")


class Calibration(Base):
    __tablename__ = "calibrations"
    __table_args__ = (
        CheckConstraint(
            "subsystem IN ('ground_clearance','camera_nozzle','camera_weeder','imu_level',"
            "'obstacle_sensors','tank_level','battery_curve')",
            name="ck_calibrations_subsystem",
        ),
        Index("ix_calibrations_robot_subsystem_active", "robot_id", "subsystem", "is_active"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    robot_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("robots.id", ondelete="CASCADE"), nullable=False
    )
    subsystem: Mapped[str] = mapped_column(String(40), nullable=False)
    params_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    calibrated_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)


class SessionOfWork(Base):
    __tablename__ = "sessions_of_work"
    __table_args__ = (
        CheckConstraint(DATA_SOURCE_CHECK, name="ck_sessions_of_work_source"),
        Index("ix_sessions_of_work_robot_source_started", "robot_id", "source", "started_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    robot_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("robots.id", ondelete="CASCADE"), nullable=False
    )
    operator_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    ended_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    start_battery_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    end_battery_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class TelemetrySample(Base):
    __tablename__ = "telemetry_samples"
    __table_args__ = (
        CheckConstraint(DATA_SOURCE_CHECK, name="ck_telemetry_samples_source"),
        CheckConstraint(ROBOT_MODE_CHECK, name="ck_telemetry_samples_mode"),
        Index("ix_telemetry_robot_source_recorded", "robot_id", "source", "recorded_at"),
    )

    id: Mapped[int] = mapped_column(_BIGINT_PK, primary_key=True, autoincrement=True)
    robot_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("robots.id", ondelete="CASCADE"), nullable=False
    )
    session_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("sessions_of_work.id", ondelete="SET NULL"), nullable=True
    )
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    robot_uptime_ms: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    robot_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="IDLE")
    speed_mps: Mapped[float | None] = mapped_column(Float, nullable=True)
    battery_v: Mapped[float | None] = mapped_column(Float, nullable=True)
    battery_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    battery_pct_is_estimated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    battery_charging: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    solar_w: Mapped[float | None] = mapped_column(Float, nullable=True)
    battery_health_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    tank_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    clearance_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    actuator_mm_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    tilt_roll_deg: Mapped[float | None] = mapped_column(Float, nullable=True)
    tilt_pitch_deg: Mapped[float | None] = mapped_column(Float, nullable=True)
    obstacle_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    pump_commanded: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    pump_sensed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    weeder_commanded: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    weeder_current_a: Mapped[float | None] = mapped_column(Float, nullable=True)
    gps_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    gps_lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    sensor_health_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    estop_latched: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class Detection(Base):
    __tablename__ = "detections"
    __table_args__ = (
        CheckConstraint(DATA_SOURCE_CHECK, name="ck_detections_source"),
        CheckConstraint(DETECTION_CATEGORY_CHECK, name="ck_detections_category"),
        Index("ix_detections_robot_source_detected", "robot_id", "source", "detected_at"),
        Index("ix_detections_category_label", "category", "class_label"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    robot_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("robots.id", ondelete="CASCADE"), nullable=False
    )
    session_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("sessions_of_work.id", ondelete="SET NULL"), nullable=True
    )
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    detected_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    frame_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    class_label: Mapped[str] = mapped_column(String(80), nullable=False)
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    bbox_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    in_spray_zone: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    in_weeder_zone: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    snapshot_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    follow_up_verified_removed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class SprayEvent(Base):
    __tablename__ = "spray_events"
    __table_args__ = (
        CheckConstraint(DATA_SOURCE_CHECK, name="ck_spray_events_source"),
        CheckConstraint(CONTROL_MODE_CHECK, name="ck_spray_events_control_mode"),
        Index("ix_spray_events_robot_source_started", "robot_id", "source", "started_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    robot_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("robots.id", ondelete="CASCADE"), nullable=False
    )
    session_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("sessions_of_work.id", ondelete="SET NULL"), nullable=True
    )
    detection_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("detections.id", ondelete="SET NULL"), nullable=True
    )
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    control_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    ended_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    duration_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    estimated_volume_ml: Mapped[float | None] = mapped_column(Float, nullable=True)
    pwm_duty_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    pump_sensed_confirmed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    stop_reason: Mapped[str | None] = mapped_column(String(120), nullable=True)


class WeedingEvent(Base):
    __tablename__ = "weeding_events"
    __table_args__ = (
        CheckConstraint(DATA_SOURCE_CHECK, name="ck_weeding_events_source"),
        CheckConstraint(CONTROL_MODE_CHECK, name="ck_weeding_events_control_mode"),
        Index("ix_weeding_events_robot_source_started", "robot_id", "source", "started_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    robot_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("robots.id", ondelete="CASCADE"), nullable=False
    )
    session_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("sessions_of_work.id", ondelete="SET NULL"), nullable=True
    )
    detection_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("detections.id", ondelete="SET NULL"), nullable=True
    )
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    control_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    ended_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    duration_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    action_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    verified_removed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    avg_current_a: Mapped[float | None] = mapped_column(Float, nullable=True)
    stop_reason: Mapped[str | None] = mapped_column(String(120), nullable=True)


class Command(Base):
    __tablename__ = "commands"
    __table_args__ = (
        CheckConstraint(DATA_SOURCE_CHECK, name="ck_commands_source"),
        CheckConstraint(COMMAND_LIFECYCLE_CHECK, name="ck_commands_lifecycle"),
        UniqueConstraint("session_id", "sequence", name="uq_commands_session_sequence"),
        Index("ix_commands_robot_source_requested", "robot_id", "source", "requested_at"),
    )

    command_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    robot_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("robots.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    session_id: Mapped[str] = mapped_column(String(36), nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    type: Mapped[str] = mapped_column(String(48), nullable=False)
    params_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    ttl_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    robot_uptime_ms: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    lifecycle: Mapped[str] = mapped_column(String(16), nullable=False, default="PENDING")
    reject_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    requested_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    acked_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        CheckConstraint(DATA_SOURCE_CHECK, name="ck_alerts_source"),
        CheckConstraint(ALERT_SEVERITY_CHECK, name="ck_alerts_severity"),
        Index("ix_alerts_robot_source_raised", "robot_id", "source", "raised_at"),
        Index("ix_alerts_resolved_at", "resolved_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    robot_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("robots.id", ondelete="CASCADE"), nullable=False
    )
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    details_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    raised_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    acknowledged_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    acknowledged_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        CheckConstraint("source IS NULL OR source IN ('simulated', 'hardware')", name="ck_audit_logs_source"),
        Index("ix_audit_logs_created_at", "created_at"),
        Index("ix_audit_logs_user_created", "user_id", "created_at"),
        Index("ix_audit_logs_robot_created", "robot_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(_BIGINT_PK, primary_key=True, autoincrement=True)
    user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    robot_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("robots.id", ondelete="SET NULL"), nullable=True
    )
    source: Mapped[str | None] = mapped_column(String(16), nullable=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    command_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("commands.command_id", ondelete="SET NULL"), nullable=True
    )
    result: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)


class DailySummary(Base):
    __tablename__ = "daily_summaries"
    __table_args__ = (
        CheckConstraint(DATA_SOURCE_CHECK, name="ck_daily_summaries_source"),
        UniqueConstraint("robot_id", "summary_date", "source", name="uq_daily_summaries_robot_date_source"),
        Index("ix_daily_summaries_robot_source_date", "robot_id", "source", "summary_date"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    robot_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("robots.id", ondelete="CASCADE"), nullable=False
    )
    summary_date: Mapped[date] = mapped_column(Date, nullable=False)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    working_hours: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    weeds_detected: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    weeding_actions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    weeds_verified_removed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    spray_duration_s: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    estimated_spray_volume_ml: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    battery_energy_wh_est: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    fault_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, nullable=False, default=utc_now, onupdate=utc_now
    )
