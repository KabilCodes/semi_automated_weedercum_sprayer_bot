from __future__ import annotations

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

EXPECTED_TABLES = {
    "users",
    "refresh_tokens",
    "password_reset_tokens",
    "robots",
    "robot_settings",
    "calibrations",
    "sessions_of_work",
    "telemetry_samples",
    "detections",
    "spray_events",
    "weeding_events",
    "commands",
    "alerts",
    "audit_logs",
    "daily_summaries",
}


def test_alembic_upgrade_downgrade_and_constraints(tmp_path: Path) -> None:
    backend_dir = Path(__file__).resolve().parents[1]
    db_file = tmp_path / "alembic_test.db"
    url = f"sqlite:///{db_file.as_posix()}"

    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)

    command.upgrade(cfg, "head")

    engine = create_engine(url, future=True)
    try:
        tables = set(inspect(engine).get_table_names())
        assert EXPECTED_TABLES.issubset(tables), f"Missing tables: {EXPECTED_TABLES - tables}"

        with engine.begin() as conn:
            conn.execute(text("PRAGMA foreign_keys=ON"))
            conn.execute(
                text(
                    "INSERT INTO robots (id, name, hardware_profile, created_at) "
                    "VALUES ('r1', 'Bot', '{}', '2026-12-23T00:00:00+00:00')"
                )
            )
            # Invalid source must fail CHECK constraint
            with pytest.raises(IntegrityError):
                conn.execute(
                    text(
                        "INSERT INTO alerts (id, robot_id, source, severity, code, message, raised_at) "
                        "VALUES ('a1', 'r1', 'fake_source', 'info', 'TEST', 'msg', '2026-12-23T00:00:00+00:00')"
                    )
                )

            # Invalid clearance bounds (> 450mm) must fail CHECK constraint
            with pytest.raises(IntegrityError):
                conn.execute(
                    text(
                        "INSERT INTO robot_settings (robot_id, operating_mode_config, low_battery_pct, "
                        "critical_battery_pct, low_tank_pct, obstacle_stop_cm, max_tilt_deg, max_spray_run_s, "
                        "clearance_min_mm, clearance_max_mm, clearance_tolerance_mm, detection_conf_threshold, "
                        "telemetry_retention_days, updated_at) "
                        "VALUES ('r1', 'demo', 30, 15, 15, 60, 18, 120, 300, 500, 15, 0.55, 30, "
                        "'2026-12-23T00:00:00+00:00')"
                    )
                )
    finally:
        engine.dispose()

    command.downgrade(cfg, "base")
    engine = create_engine(url, future=True)
    try:
        remaining = set(inspect(engine).get_table_names()) - {"alembic_version"}
        assert not (EXPECTED_TABLES & remaining)
    finally:
        engine.dispose()
