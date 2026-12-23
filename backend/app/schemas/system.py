from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class ConnectionTriad(BaseModel):
    app_to_server: Literal["connected"]
    server_to_esp32: Literal["disconnected", "connected", "stale"]
    server_to_pi: Literal["disconnected", "connected", "stale"]


class HardwareProfileFlags(BaseModel):
    gps_enabled: bool
    bms_enabled: bool
    solar_current_enabled: bool
    pump_feedback_enabled: bool
    weeder_current_enabled: bool
    spray_pwm_enabled: bool


class HealthResponse(BaseModel):
    status: Literal["ok"]
    environment: Literal["development", "testing", "production"]
    operating_mode: Literal["demo", "hardware"]
    default_robot_id: str
    robot_name: str
    robot_reported_mode: Literal["IDLE", "MANUAL", "AUTO", "ESTOPPED", "FAULT"] | None
    connections: ConnectionTriad
    hardware_profile: HardwareProfileFlags
    smtp_configured: bool
    phase: int


class EstopNotSentResponse(BaseModel):
    state: Literal["NOT_SENT_OFFLINE"]
    confirmed: bool = False
    message: str
    guidance: str
