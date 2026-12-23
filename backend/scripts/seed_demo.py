"""Idempotent DEMO MODE seed script for AgriGuardian.

STRICT SAFETY GUARD:
- Refuses to run unless AGRIGUARDIAN_MODE=demo.
- Never seeds accounts or fake telemetry in REAL HARDWARE mode.
- Uses deterministic UUIDs so running twice produces ZERO duplicates.
- Every history record is tagged source="simulated".

Usage (from backend/):
  python -m scripts.seed_demo
"""
from __future__ import annotations

import math
import sys
import uuid
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import select

from app.config import get_settings
from app.core.security import hash_password
from app.db.models import (
    Alert,
    AuditLog,
    DailySummary,
    Detection,
    Robot,
    SessionOfWork,
    SprayEvent,
    TelemetrySample,
    User,
    WeedingEvent,
)
from app.db.session import get_session_factory, init_engine
from app.services.bootstrap import ensure_default_robot

DEMO_NAMESPACE = uuid.UUID("a971f000-0000-4000-8000-000000000001")
DEMO_ACCOUNTS = [
    ("admin@demo.local", "Demo Admin", "admin", "Demo@12345"),
    ("operator@demo.local", "Demo Operator", "operator", "Demo@12345"),
    ("viewer@demo.local", "Demo Viewer", "viewer", "Demo@12345"),
]


def _det_id(tag: str) -> str:
    return str(uuid.uuid5(DEMO_NAMESPACE, tag))


def seed_demo() -> int:
    settings = get_settings()
    if settings.agriguardian_mode != "demo":
        print(
            f"REFUSED: scripts.seed_demo only runs when AGRIGUARDIAN_MODE=demo (current={settings.agriguardian_mode}).",
            file=sys.stderr,
        )
        return 1

    init_engine(settings.database_url)
    db = get_session_factory()()
    try:
        robot: Robot = ensure_default_robot(db)
        robot.hardware_profile = {
            "gps_enabled": False,
            "bms_enabled": False,
            "solar_current_enabled": True,
            "pump_feedback_enabled": True,
            "weeder_current_enabled": True,
            "spray_pwm_enabled": True,
        }
        robot.esp32_fw_version = "0.2.0-sim"
        robot.ai_service_version = "0.2.0-sim"
        db.flush()

        # 1. Demo accounts (idempotent)
        created_users = 0
        op_id: str | None = None
        admin_id: str | None = None
        for email, full_name, role, password in DEMO_ACCOUNTS:
            existing = db.scalar(select(User).where(User.email == email))
            if existing is None:
                user = User(
                    id=_det_id(f"user:{email}"),
                    email=email,
                    full_name=full_name,
                    password_hash=hash_password(password),
                    role=role,
                    is_active=True,
                )
                db.add(user)
                db.flush()
                created_users += 1
                existing = user
            if role == "operator":
                op_id = existing.id
            elif role == "admin":
                admin_id = existing.id

        # 2. Check if 30-day simulated history is already seeded (per deterministic key)
        today = date.today()
        created_days = 0
        created_alerts = 0
        for offset in range(29, -1, -1):
            d = today - timedelta(days=offset)
            day_tag = d.isoformat()
            wave = math.sin(offset * 0.55)
            work_hours = round(2.2 + 0.9 * (0.5 + 0.5 * wave), 2)
            weeds_detected = 38 + int(22 * (0.5 + 0.5 * wave))
            weeding_actions = weeds_detected - (6 + offset % 4)
            verified_removed = max(0, weeding_actions - (5 + offset % 5))
            spray_duration_s = round(420.0 + 180.0 * (0.5 + 0.5 * math.cos(offset * 0.4)), 1)
            est_spray_ml = round(spray_duration_s * 12.5, 1)  # Simulated ~0.75 L/min effective pulse
            batt_wh = round(140.0 + 55.0 * (0.5 + 0.5 * wave), 1)
            fault_count = 1 if offset in (22, 14, 7, 2) else 0

            # DailySummary (idempotent via unique (robot_id, summary_date, source))
            existing_sum = db.scalar(
                select(DailySummary).where(
                    DailySummary.robot_id == robot.id,
                    DailySummary.summary_date == d,
                    DailySummary.source == "simulated",
                )
            )
            if existing_sum is None:
                db.add(
                    DailySummary(
                        id=_det_id(f"daily:{robot.id}:{day_tag}"),
                        robot_id=robot.id,
                        summary_date=d,
                        source="simulated",
                        working_hours=work_hours,
                        weeds_detected=weeds_detected,
                        weeding_actions=weeding_actions,
                        weeds_verified_removed=verified_removed,
                        spray_duration_s=spray_duration_s,
                        estimated_spray_volume_ml=est_spray_ml,
                        battery_energy_wh_est=batt_wh,
                        fault_count=fault_count,
                    )
                )
                created_days += 1

            # SessionOfWork
            sess_id = _det_id(f"session:{robot.id}:{day_tag}")
            if db.get(SessionOfWork, sess_id) is None:
                start_dt = datetime.combine(d, time(7, 30), tzinfo=timezone.utc)
                end_dt = start_dt + timedelta(hours=work_hours)
                db.add(
                    SessionOfWork(
                        id=sess_id,
                        robot_id=robot.id,
                        operator_id=op_id,
                        source="simulated",
                        started_at=start_dt,
                        ended_at=end_dt,
                        start_battery_pct=92.0,
                        end_battery_pct=round(max(40.0, 92.0 - work_hours * 11.0), 1),
                        notes="Seeded simulated field patrol session",
                    )
                )
                db.flush()

            # SprayEvent (1 per day)
            spray_id = _det_id(f"spray:{robot.id}:{day_tag}")
            if db.get(SprayEvent, spray_id) is None:
                start_dt = datetime.combine(d, time(8, 15), tzinfo=timezone.utc)
                db.add(
                    SprayEvent(
                        id=spray_id,
                        robot_id=robot.id,
                        session_id=sess_id,
                        source="simulated",
                        control_mode="auto" if offset % 3 != 0 else "manual",
                        started_at=start_dt,
                        ended_at=start_dt + timedelta(seconds=spray_duration_s),
                        duration_s=spray_duration_s,
                        estimated_volume_ml=est_spray_ml,
                        pwm_duty_pct=85.0,
                        pump_sensed_confirmed=True,
                        stop_reason="Zone cycle completed",
                    )
                )

            # WeedingEvent (1 per day)
            weed_ev_id = _det_id(f"weedev:{robot.id}:{day_tag}")
            if db.get(WeedingEvent, weed_ev_id) is None:
                start_dt = datetime.combine(d, time(9, 0), tzinfo=timezone.utc)
                db.add(
                    WeedingEvent(
                        id=weed_ev_id,
                        robot_id=robot.id,
                        session_id=sess_id,
                        source="simulated",
                        control_mode="auto" if offset % 2 == 0 else "manual",
                        started_at=start_dt,
                        ended_at=start_dt + timedelta(minutes=38),
                        duration_s=2280.0,
                        action_count=weeding_actions,
                        verified_removed_count=verified_removed,
                        avg_current_a=4.6,
                        stop_reason="Row pass completed",
                    )
                )

            # Detection samples (2 per day for searchable history)
            for idx in (0, 1):
                det_row_id = _det_id(f"det:{robot.id}:{day_tag}:{idx}")
                if db.get(Detection, det_row_id) is None:
                    is_person = offset in (14, 2) and idx == 1
                    db.add(
                        Detection(
                            id=det_row_id,
                            robot_id=robot.id,
                            session_id=sess_id,
                            source="simulated",
                            detected_at=datetime.combine(d, time(8 + idx * 2, 20), tzinfo=timezone.utc),
                            frame_id=f"sim-{day_tag}-{idx}",
                            model_name="demo-synthetic-weed-sim",
                            model_version="1.0.0-sim",
                            class_label="person" if is_person else ("broadleaf_weed" if idx == 0 else "grass_weed"),
                            category="person" if is_person else "weed",
                            confidence=0.93 if is_person else round(0.71 + (idx * 0.11) + (offset % 5) * 0.02, 2),
                            bbox_json={"x": 0.42, "y": 0.50, "w": 0.18, "h": 0.20},
                            in_spray_zone=not is_person,
                            in_weeder_zone=not is_person,
                            follow_up_verified_removed=None if is_person else (True if (offset + idx) % 3 != 0 else False),
                        )
                    )

            # Telemetry sample points (4 per day -> 120 points across 30 days)
            for slot_idx, hour in enumerate((6, 10, 14, 18)):
                rec_at = datetime.combine(d, time(hour, 0), tzinfo=timezone.utc)
                existing_tel = db.scalar(
                    select(TelemetrySample).where(
                        TelemetrySample.robot_id == robot.id,
                        TelemetrySample.source == "simulated",
                        TelemetrySample.recorded_at == rec_at,
                    )
                )
                if existing_tel is None:
                    batt = [82.0, 68.0, 74.0, 78.0][slot_idx] + math.sin(offset * 0.5) * 6.0
                    batt = round(max(32.0, min(98.0, batt)), 1)
                    solar = [18.0, 165.0, 198.0, 42.0][slot_idx]
                    db.add(
                        TelemetrySample(
                            robot_id=robot.id,
                            session_id=sess_id,
                            source="simulated",
                            recorded_at=rec_at,
                            robot_uptime_ms=(slot_idx + 1) * 3_600_000,
                            robot_mode="IDLE" if hour in (6, 18) else "AUTO",
                            speed_mps=0.0 if hour in (6, 18) else 0.45,
                            battery_v=round(21.6 + (batt / 100.0) * 5.4, 2),
                            battery_pct=batt,
                            battery_pct_is_estimated=True,
                            battery_charging=solar > 60,
                            solar_w=solar,
                            tank_pct=round(max(20.0, 95.0 - slot_idx * 14.0), 1),
                            clearance_mm=375.0,
                            actuator_mm_json={"fl": 375.0, "fr": 375.0, "rl": 375.0, "rr": 375.0},
                            tilt_roll_deg=0.8,
                            tilt_pitch_deg=0.5,
                            pump_commanded=False,
                            pump_sensed=False,
                            weeder_commanded=False,
                            weeder_current_a=0.0,
                            estop_latched=False,
                        )
                    )

            # Seed representative alerts
            if offset in (22, 14, 7, 2, 0):
                alert_specs = {
                    22: ("warning", "OBSTACLE_STOP", "Front obstacle detected at 44 cm; forward motion stopped."),
                    14: ("critical", "PERSON_DETECTED", "Person entered camera safety zone; sprayer and weeder halted."),
                    7: ("warning", "TANK_LOW", "Tank reached 14% (2.8 L remaining); refill recommended."),
                    2: ("warning", "BATTERY_LOW", "Battery dropped to 28% (below 30% warning threshold)."),
                    0: ("info", "DEMO_READY", "Demo simulator initialized: Battery 78%, solar charging, tank 14/20 L, clearance 375 mm, IDLE."),
                }
                sev, code, msg = alert_specs[offset]
                aid = _det_id(f"alert:{robot.id}:{day_tag}:{code}")
                if db.get(Alert, aid) is None:
                    raised = datetime.combine(d, time(10, 30), tzinfo=timezone.utc)
                    db.add(
                        Alert(
                            id=aid,
                            robot_id=robot.id,
                            source="simulated",
                            severity=sev,
                            code=code,
                            message=msg,
                            raised_at=raised,
                            resolved_at=None if offset == 0 else raised + timedelta(minutes=12),
                        )
                    )
                    created_alerts += 1

        # Audit marker (once)
        marker_reason = "Seeded initial 30-day simulated demo dataset"
        has_marker = db.scalar(
            select(AuditLog).where(AuditLog.action == "demo.seed", AuditLog.reason == marker_reason)
        )
        if has_marker is None:
            db.add(
                AuditLog(
                    user_id=admin_id,
                    robot_id=robot.id,
                    source="simulated",
                    action="demo.seed",
                    result="SUCCESS",
                    reason=marker_reason,
                )
            )

        db.commit()
        print(
            f"Demo seed complete (source=simulated): +{created_users} accounts, +{created_days} daily summaries, +{created_alerts} alerts (idempotent)."
        )
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(seed_demo())
