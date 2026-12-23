from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user, require_admin, require_operator_or_admin
from app.db.models import (
    Alert,
    Command,
    Detection,
    RobotSettings,
    SprayEvent,
    TelemetrySample,
    User,
    WeedingEvent,
)
from app.db.session import get_db
from app.services.audit_service import record_audit_log
from app.services.control_lock import control_lock_manager
from app.services.robot_runtime import runtime

router = APIRouter(prefix="/robots", tags=["robots"])


class CommandRequest(BaseModel):
    type: str = Field(min_length=2, max_length=48)
    params: dict[str, Any] = Field(default_factory=dict)
    ttl_ms: int = Field(default=2500, ge=100, le=15000)


class SettingsUpdateRequest(BaseModel):
    low_battery_pct: float | None = Field(default=None, ge=10, le=60)
    critical_battery_pct: float | None = Field(default=None, ge=5, le=40)
    low_tank_pct: float | None = Field(default=None, ge=5, le=50)
    obstacle_stop_cm: float | None = Field(default=None, ge=20, le=200)
    max_tilt_deg: float | None = Field(default=None, ge=5, le=35)
    max_spray_run_s: int | None = Field(default=None, ge=10, le=600)
    detection_conf_threshold: float | None = Field(default=None, ge=0.1, le=0.95)


class ModeSwitchRequest(BaseModel):
    mode: Literal["demo", "hardware"]
    confirmed: bool = False


@router.get("/{robot_id}/state")
def get_robot_state(
    robot_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    snap = runtime.get_snapshot()
    settings = db.get(RobotSettings, robot_id)
    snap["settings"] = (
        {
            "low_battery_pct": settings.low_battery_pct,
            "critical_battery_pct": settings.critical_battery_pct,
            "low_tank_pct": settings.low_tank_pct,
            "obstacle_stop_cm": settings.obstacle_stop_cm,
            "max_tilt_deg": settings.max_tilt_deg,
            "max_spray_run_s": settings.max_spray_run_s,
            "clearance_min_mm": settings.clearance_min_mm,
            "clearance_max_mm": settings.clearance_max_mm,
            "detection_conf_threshold": settings.detection_conf_threshold,
            "telemetry_retention_days": settings.telemetry_retention_days,
        }
        if settings
        else None
    )
    return snap


@router.post("/{robot_id}/lock")
def acquire_lock(
    robot_id: str,
    request: Request,
    current_user: User = Depends(require_operator_or_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ok, holder, msg = control_lock_manager.acquire(
        robot_id, current_user.id, current_user.full_name, current_user.email
    )
    record_audit_log(
        db,
        user_id=current_user.id,
        robot_id=robot_id,
        source=runtime.source,
        action="control_lock.acquire",
        result="SUCCESS" if ok else "REJECTED",
        reason=msg,
        ip_address=get_client_ip(request),
    )
    db.commit()
    if not ok:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=msg)
    return {"holder": holder, "message": msg}


@router.delete("/{robot_id}/lock")
def release_lock(
    robot_id: str,
    request: Request,
    current_user: User = Depends(require_operator_or_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    released = control_lock_manager.release(robot_id, current_user.id, force=False)
    if released:
        runtime.send_command("STOP_MOTION", {}, ttl_ms=1500)
    record_audit_log(
        db,
        user_id=current_user.id,
        robot_id=robot_id,
        source=runtime.source,
        action="control_lock.release",
        result="SUCCESS" if released else "NO_OP",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"released": released}


@router.post("/{robot_id}/lock/force-release")
def force_release_lock(
    robot_id: str,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    released = control_lock_manager.release(robot_id, admin.id, force=True)
    runtime.send_command("STOP_MOTION", {}, ttl_ms=1500)
    record_audit_log(
        db,
        user_id=admin.id,
        robot_id=robot_id,
        source=runtime.source,
        action="control_lock.force_release",
        result="SUCCESS" if released else "NO_OP",
        reason="Administrator forced control lock release and halted motion.",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"released": released}


@router.post("/{robot_id}/commands")
def issue_command(
    robot_id: str,
    payload: CommandRequest,
    request: Request,
    current_user: User = Depends(require_operator_or_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    # Non-emergency motion/tool commands require holding the control lock (unless STOP_MOTION)
    if payload.type not in ("STOP_MOTION", "CONFIG_UPDATE", "HEARTBEAT"):
        holder = control_lock_manager.get(robot_id)
        if holder is None or holder["user_id"] != current_user.id:
            # Auto-acquire lock if completely free so interactive single-operator demo feels smooth,
            # while strictly blocking a second operator when someone else holds the lock!
            ok, existing_holder, msg = control_lock_manager.acquire(
                robot_id, current_user.id, current_user.full_name, current_user.email
            )
            if not ok:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Cannot send command: {msg} (currently held by {existing_holder['full_name'] if existing_holder else 'another user'}).",
                )
        else:
            control_lock_manager.ping(robot_id, current_user.id)

    if payload.type == "CALIBRATE_RUN" and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators may run sensor or motor calibration.",
        )

    env, ack = runtime.send_command(payload.type, payload.params, ttl_ms=payload.ttl_ms)

    # Persist non-heartbeat commands to commands + audit_logs
    if payload.type != "HEARTBEAT":
        now = datetime.now(timezone.utc)
        cmd_row = Command(
            command_id=env["command_id"],
            robot_id=robot_id,
            user_id=current_user.id,
            session_id=env["session_id"],
            sequence=env["sequence"],
            source=env["source"],
            type=env["type"],
            params_json=env["params"],
            ttl_ms=env["ttl_ms"],
            robot_uptime_ms=env["robot_uptime_ms"],
            lifecycle=ack["lifecycle"],
            reject_reason=ack.get("reason"),
            requested_at=now,
            acked_at=now,
            completed_at=now if ack["lifecycle"] == "COMPLETED" else None,
        )
        db.add(cmd_row)
        db.flush()
        record_audit_log(
            db,
            user_id=current_user.id,
            robot_id=robot_id,
            source=env["source"],
            command_id=env["command_id"],
            action=f"cmd.{env['type'].lower()}",
            result=ack["lifecycle"],
            reason=ack.get("reason"),
            ip_address=get_client_ip(request),
        )
        db.commit()

    return {"command": env, "ack": ack, "telemetry": runtime.get_snapshot()["telemetry"]}


@router.patch("/{robot_id}/settings")
def update_robot_settings(
    robot_id: str,
    payload: SettingsUpdateRequest,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    row = db.get(RobotSettings, robot_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Robot settings not found.")

    updates = payload.model_dump(exclude_none=True)
    new_low = updates.get("low_battery_pct", row.low_battery_pct)
    new_crit = updates.get("critical_battery_pct", row.critical_battery_pct)
    if new_low <= new_crit:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Low battery threshold must be greater than critical battery threshold.",
        )

    for key, val in updates.items():
        setattr(row, key, val)
    row.updated_by = admin.id

    runtime.send_command("CONFIG_UPDATE", updates, ttl_ms=2500)
    record_audit_log(
        db,
        user_id=admin.id,
        robot_id=robot_id,
        source=runtime.source,
        action="settings.updated",
        result="SUCCESS",
        reason=f"Updated keys: {', '.join(sorted(updates.keys()))}",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(row)
    return {
        "low_battery_pct": row.low_battery_pct,
        "critical_battery_pct": row.critical_battery_pct,
        "low_tank_pct": row.low_tank_pct,
        "obstacle_stop_cm": row.obstacle_stop_cm,
        "max_tilt_deg": row.max_tilt_deg,
        "max_spray_run_s": row.max_spray_run_s,
        "clearance_min_mm": row.clearance_min_mm,
        "clearance_max_mm": row.clearance_max_mm,
        "detection_conf_threshold": row.detection_conf_threshold,
    }


@router.post("/{robot_id}/mode")
def switch_operating_mode(
    robot_id: str,
    payload: ModeSwitchRequest,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if not payload.confirmed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Switching operating mode requires explicit confirmation.",
        )
    ok, msg = runtime.switch_mode(payload.mode)
    if not ok:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=msg)
    row = db.get(RobotSettings, robot_id)
    if row is not None:
        row.operating_mode_config = payload.mode
        row.updated_by = admin.id
    record_audit_log(
        db,
        user_id=admin.id,
        robot_id=robot_id,
        source=runtime.source,
        action="mode.switched",
        result="SUCCESS",
        reason=msg,
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"operating_mode": runtime.mode, "message": msg}


@router.get("/{robot_id}/history/telemetry")
def get_telemetry_history(
    robot_id: str,
    limit: int = Query(default=200, ge=1, le=1000),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(TelemetrySample)
        .where(TelemetrySample.robot_id == robot_id, TelemetrySample.source == runtime.source)
        .order_by(desc(TelemetrySample.recorded_at))
        .limit(limit)
    ).all()
    rows.reverse()
    return [
        {
            "recorded_at": r.recorded_at.isoformat(),
            "source": r.source,
            "battery_pct": r.battery_pct,
            "battery_v": r.battery_v,
            "solar_w": r.solar_w,
            "tank_pct": r.tank_pct,
            "clearance_mm": r.clearance_mm,
            "speed_mps": r.speed_mps,
        }
        for r in rows
    ]


@router.get("/{robot_id}/history/detections")
def get_detections_history(
    robot_id: str,
    category: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    stmt = select(Detection).where(Detection.robot_id == robot_id, Detection.source == runtime.source)
    if category:
        stmt = stmt.where(Detection.category == category)
    rows = db.scalars(stmt.order_by(desc(Detection.detected_at)).limit(limit)).all()
    return [
        {
            "id": d.id,
            "source": d.source,
            "detected_at": d.detected_at.isoformat(),
            "model_name": d.model_name,
            "model_version": d.model_version,
            "class_label": d.class_label,
            "category": d.category,
            "confidence": d.confidence,
            "in_spray_zone": d.in_spray_zone,
            "follow_up_verified_removed": d.follow_up_verified_removed,
        }
        for d in rows
    ]


@router.get("/{robot_id}/history/spray")
def get_spray_history(
    robot_id: str,
    limit: int = Query(default=50, ge=1, le=200),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(SprayEvent)
        .where(SprayEvent.robot_id == robot_id, SprayEvent.source == runtime.source)
        .order_by(desc(SprayEvent.started_at))
        .limit(limit)
    ).all()
    return [
        {
            "id": s.id,
            "source": s.source,
            "control_mode": s.control_mode,
            "started_at": s.started_at.isoformat(),
            "duration_s": s.duration_s,
            "estimated_volume_ml": s.estimated_volume_ml,
            "pump_sensed_confirmed": s.pump_sensed_confirmed,
            "stop_reason": s.stop_reason,
        }
        for s in rows
    ]


@router.get("/{robot_id}/history/weeding")
def get_weeding_history(
    robot_id: str,
    limit: int = Query(default=50, ge=1, le=200),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(WeedingEvent)
        .where(WeedingEvent.robot_id == robot_id, WeedingEvent.source == runtime.source)
        .order_by(desc(WeedingEvent.started_at))
        .limit(limit)
    ).all()
    return [
        {
            "id": w.id,
            "source": w.source,
            "control_mode": w.control_mode,
            "started_at": w.started_at.isoformat(),
            "duration_s": w.duration_s,
            "action_count": w.action_count,
            "verified_removed_count": w.verified_removed_count,
            "avg_current_a": w.avg_current_a,
            "stop_reason": w.stop_reason,
        }
        for w in rows
    ]


@router.get("/{robot_id}/history/alerts")
def get_alerts_history(
    robot_id: str,
    limit: int = Query(default=30, ge=1, le=200),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(Alert)
        .where(Alert.robot_id == robot_id, Alert.source == runtime.source)
        .order_by(desc(Alert.raised_at))
        .limit(limit)
    ).all()
    return [
        {
            "id": a.id,
            "source": a.source,
            "severity": a.severity,
            "code": a.code,
            "message": a.message,
            "raised_at": a.raised_at.isoformat(),
            "resolved_at": a.resolved_at.isoformat() if a.resolved_at else None,
        }
        for a in rows
    ]


@router.get("/{robot_id}/history/commands")
def get_commands_history(
    robot_id: str,
    limit: int = Query(default=40, ge=1, le=200),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(Command)
        .where(Command.robot_id == robot_id, Command.source == runtime.source)
        .order_by(desc(Command.requested_at))
        .limit(limit)
    ).all()
    return [
        {
            "command_id": c.command_id,
            "sequence": c.sequence,
            "source": c.source,
            "type": c.type,
            "lifecycle": c.lifecycle,
            "reject_reason": c.reject_reason,
            "requested_at": c.requested_at.isoformat(),
        }
        for c in rows
    ]
