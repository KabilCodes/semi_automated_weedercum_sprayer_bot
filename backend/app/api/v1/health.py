from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import Robot
from app.db.session import get_db
from app.schemas.system import ConnectionTriad, HardwareProfileFlags, HealthResponse
from app.services.robot_runtime import runtime

router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthResponse)
def get_health(db: Session = Depends(get_db)) -> HealthResponse:
    settings = get_settings()
    robot = db.get(Robot, settings.default_robot_id)
    flags = HardwareProfileFlags(**runtime.hardware_profile_flags())
    triad = runtime.connection_triad()
    snap = runtime.get_snapshot()
    telemetry = snap["telemetry"] or {}
    return HealthResponse(
        status="ok",
        environment=settings.agriguardian_env,
        operating_mode=runtime.mode,  # type: ignore[arg-type]
        default_robot_id=settings.default_robot_id,
        robot_name=robot.name if robot else "AgriGuardian Prototype",
        robot_reported_mode=telemetry.get("robot_mode") if triad["server_to_esp32"] == "connected" else None,
        connections=ConnectionTriad(
            app_to_server="connected",
            server_to_esp32=triad["server_to_esp32"],  # type: ignore[arg-type]
            server_to_pi=triad["server_to_pi"],  # type: ignore[arg-type]
        ),
        hardware_profile=flags,
        smtp_configured=settings.smtp_configured,
        phase=3,
    )
