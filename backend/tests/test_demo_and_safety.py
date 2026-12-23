from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import Alert, DailySummary, Detection, SprayEvent, TelemetrySample, User, WeedingEvent
from app.services.robot_runtime import runtime
from scripts.seed_demo import seed_demo
from tests.conftest import auth_headers


def test_demo_initial_values_and_interlocks(client: TestClient, make_user) -> None:
    admin = make_user("a@demo.local", "Demo@12345", "Admin", role="admin")
    hdr = auth_headers(client, admin.email, "Demo@12345")

    state = client.get("/api/v1/robots/agri-01/state", headers=hdr).json()
    tel = state["telemetry"]
    assert round(tel["battery_pct"]) == 78
    assert tel["battery_charging"] is True
    assert tel["tank_liters"] == 14.0
    assert tel["tank_capacity_liters"] == 20.0
    assert tel["clearance_mm"] == 375.0
    assert tel["speed_mps"] == 0.0
    assert tel["robot_mode"] == "IDLE"
    assert tel["source"] == "simulated"

    # Clearance bounds 300-450 enforced
    bad_clr = client.post(
        "/api/v1/robots/agri-01/commands",
        json={"type": "CLEARANCE_SET", "params": {"target_mm": 500, "confirmed": True}},
        headers=hdr,
    )
    assert bad_clr.json()["ack"]["lifecycle"] == "REJECTED"

    # Large clearance change (>30mm) requires confirmation
    unconf_clr = client.post(
        "/api/v1/robots/agri-01/commands",
        json={"type": "CLEARANCE_SET", "params": {"target_mm": 430, "confirmed": False}},
        headers=hdr,
    )
    assert unconf_clr.json()["ack"]["lifecycle"] == "REJECTED"

    # Empty tank blocks spray
    client.post("/api/v1/demo/faults/empty_tank", json={"active": True}, headers=hdr)
    spray_blocked = client.post(
        "/api/v1/robots/agri-01/commands",
        json={"type": "SPRAY_SET", "params": {"mode": "manual", "enabled": True, "confirmed": True}},
        headers=hdr,
    )
    assert spray_blocked.json()["ack"]["lifecycle"] == "REJECTED"
    client.post("/api/v1/demo/faults/empty_tank", json={"active": False}, headers=hdr)

    # Low battery (12%) blocks AUTO mode
    client.post("/api/v1/demo/faults/low_battery", json={"active": True}, headers=hdr)
    auto_blocked = client.post(
        "/api/v1/robots/agri-01/commands",
        json={"type": "SET_MODE", "params": {"mode": "AUTO", "confirmed": True}},
        headers=hdr,
    )
    assert auto_blocked.json()["ack"]["lifecycle"] == "REJECTED"
    client.post("/api/v1/demo/faults/low_battery", json={"active": False}, headers=hdr)

    # Unconfirmed E-stop fault returns 202 NOT_CONFIRMED (never optimistic)
    client.post("/api/v1/demo/faults/unconfirmed_estop", json={"active": True}, headers=hdr)
    est = client.post("/api/v1/robots/agri-01/estop", headers=hdr)
    assert est.status_code == 202
    assert est.json()["confirmed"] is False
    assert est.json()["state"] == "NOT_CONFIRMED"
    assert "physical stop button" in est.json()["guidance"].lower()

    # Fault injection blocked in hardware mode
    runtime.reset_for_tests(mode="hardware")
    assert client.get("/api/v1/demo/faults", headers=hdr).status_code == 403


def test_seed_demo_is_idempotent_and_refuses_hardware_mode(
    db_session: Session,
    monkeypatch,
) -> None:
    assert seed_demo() == 0
    counts_first = {
        "users": db_session.scalar(select(func.count(User.id))),
        "daily": db_session.scalar(select(func.count(DailySummary.id))),
        "telemetry": db_session.scalar(select(func.count(TelemetrySample.id))),
        "detections": db_session.scalar(select(func.count(Detection.id))),
        "spray": db_session.scalar(select(func.count(SprayEvent.id))),
        "weeding": db_session.scalar(select(func.count(WeedingEvent.id))),
        "alerts": db_session.scalar(select(func.count(Alert.id))),
    }
    assert counts_first["users"] == 3
    assert counts_first["daily"] == 30
    assert counts_first["telemetry"] == 120

    # Run a second time -> exact same counts (zero duplicates)
    assert seed_demo() == 0
    counts_second = {
        "users": db_session.scalar(select(func.count(User.id))),
        "daily": db_session.scalar(select(func.count(DailySummary.id))),
        "telemetry": db_session.scalar(select(func.count(TelemetrySample.id))),
        "detections": db_session.scalar(select(func.count(Detection.id))),
        "spray": db_session.scalar(select(func.count(SprayEvent.id))),
        "weeding": db_session.scalar(select(func.count(WeedingEvent.id))),
        "alerts": db_session.scalar(select(func.count(Alert.id))),
    }
    assert counts_second == counts_first

    # Refuses in hardware mode
    monkeypatch.setenv("AGRIGUARDIAN_MODE", "hardware")
    get_settings.cache_clear()
    assert seed_demo() == 1
    monkeypatch.setenv("AGRIGUARDIAN_MODE", "demo")
    get_settings.cache_clear()


def test_csv_and_pdf_exports_stamp_source(client: TestClient, db_session: Session) -> None:
    assert seed_demo() == 0
    hdr = auth_headers(client, "admin@demo.local", "Demo@12345")

    csv_resp = client.get("/api/v1/robots/agri-01/reports/export.csv?days=30", headers=hdr)
    assert csv_resp.status_code == 200
    assert "source=simulated" in csv_resp.text

    pdf_resp = client.get("/api/v1/robots/agri-01/reports/export.pdf?days=30", headers=hdr)
    assert pdf_resp.status_code == 200
    assert pdf_resp.content.startswith(b"%PDF")
