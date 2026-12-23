from __future__ import annotations

from fastapi.testclient import TestClient

from app.services.robot_runtime import runtime
from tests.conftest import auth_headers


def test_health_demo_and_hardware_honesty(client: TestClient) -> None:
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["operating_mode"] == "demo"
    assert body["robot_reported_mode"] == "IDLE"
    assert body["connections"]["server_to_esp32"] == "connected"
    assert body["connections"]["server_to_pi"] == "connected"
    assert body["hardware_profile"]["gps_enabled"] is False  # Honest Not available

    runtime.reset_for_tests(mode="hardware")
    hw = client.get("/api/v1/health").json()
    assert hw["operating_mode"] == "hardware"
    assert hw["robot_reported_mode"] is None
    assert hw["connections"]["server_to_esp32"] == "disconnected"
    assert hw["connections"]["server_to_pi"] == "disconnected"
    assert hw["hardware_profile"]["solar_current_enabled"] is False


def test_rbac_user_management_and_admin_guards(client: TestClient, make_user) -> None:
    admin = make_user("admin@example.com", "AdminPass!123", "Root Admin", role="admin")
    op = make_user("op@example.com", "OpPass!12345", "Field Op", role="operator")
    viewer = make_user("view@example.com", "ViewPass!1234", "Observer", role="viewer")

    admin_hdr = auth_headers(client, admin.email, "AdminPass!123")
    op_hdr = auth_headers(client, op.email, "OpPass!12345")
    view_hdr = auth_headers(client, viewer.email, "ViewPass!1234")

    assert client.get("/api/v1/users").status_code == 401
    assert client.get("/api/v1/users", headers=view_hdr).status_code == 403
    assert client.get("/api/v1/users", headers=op_hdr).status_code == 403
    assert client.get("/api/v1/users/audit-logs", headers=op_hdr).status_code == 403

    listed = client.get("/api/v1/users", headers=admin_hdr)
    assert listed.status_code == 200
    assert len(listed.json()) == 3

    assert (
        client.patch(f"/api/v1/users/{admin.id}/role", json={"role": "operator"}, headers=admin_hdr).status_code
        == 409
    )
    assert (
        client.patch(f"/api/v1/users/{admin.id}/status", json={"is_active": False}, headers=admin_hdr).status_code
        == 409
    )

    promo = client.patch(f"/api/v1/users/{viewer.id}/role", json={"role": "operator"}, headers=admin_hdr)
    assert promo.status_code == 200
    assert promo.json()["role"] == "operator"

    deact = client.patch(f"/api/v1/users/{op.id}/status", json={"is_active": False}, headers=admin_hdr)
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False
    assert client.get("/api/v1/auth/me", headers=op_hdr).status_code == 401

    logs = client.get("/api/v1/users/audit-logs", headers=admin_hdr)
    actions = {entry["action"] for entry in logs.json()}
    assert "users.role_updated" in actions
    assert "users.status_updated" in actions


def test_estop_rbac_demo_confirmed_and_hardware_offline(client: TestClient, make_user) -> None:
    admin = make_user("admin2@example.com", "AdminPass!123", "Admin Two", role="admin")
    op = make_user("op2@example.com", "OpPass!12345", "Op Two", role="operator")
    viewer = make_user("view2@example.com", "ViewPass!1234", "View Two", role="viewer")

    admin_hdr = auth_headers(client, admin.email, "AdminPass!123")
    op_hdr = auth_headers(client, op.email, "OpPass!12345")
    view_hdr = auth_headers(client, viewer.email, "ViewPass!1234")

    # Viewer cannot trigger E-stop
    assert client.post("/api/v1/robots/agri-01/estop", headers=view_hdr).status_code == 403

    # In demo mode, healthy robot confirms E-stop latch
    ok_resp = client.post("/api/v1/robots/agri-01/estop", headers=op_hdr)
    assert ok_resp.status_code == 200
    assert ok_resp.json()["confirmed"] is True
    assert ok_resp.json()["state"] == "CONFIRMED"

    # Reset requires confirmation
    assert client.post("/api/v1/robots/agri-01/estop/reset", json={"confirmed": False}, headers=admin_hdr).status_code == 400
    reset_ok = client.post("/api/v1/robots/agri-01/estop/reset", json={"confirmed": True}, headers=admin_hdr)
    assert reset_ok.status_code == 200

    # In hardware mode (offline), returns honest 503 NOT_SENT_OFFLINE
    runtime.reset_for_tests(mode="hardware")
    off_resp = client.post("/api/v1/robots/agri-01/estop", headers=admin_hdr)
    assert off_resp.status_code == 503
    assert off_resp.json()["confirmed"] is False
    assert off_resp.json()["state"] == "NOT_SENT_OFFLINE"
