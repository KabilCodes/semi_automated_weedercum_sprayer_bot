from __future__ import annotations

import asyncio
import sys
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.core.contracts import validate_contract
from app.services.control_lock import control_lock_manager

# Ensure repo root is importable so `simulator` resolves when cwd is `backend/`.
_REPO_ROOT = str(Path(__file__).resolve().parents[3])
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from simulator.camera_sim import render_simulated_frame_jpeg  # noqa: E402
from simulator.physics import AgriGuardianSimulator  # noqa: E402


class RobotRuntime:
    """Unified runtime owning the active transport (in-process demo sim or offline hardware mode)."""

    def __init__(self) -> None:
        settings = get_settings()
        self.mode: str = settings.agriguardian_mode
        self.robot_id: str = settings.default_robot_id
        self._lock = threading.RLock()
        self._sim: AgriGuardianSimulator | None = (
            AgriGuardianSimulator(robot_id=self.robot_id) if self.mode == "demo" else None
        )
        self._session_id: str = str(uuid.uuid4())
        self._seq: int = 0
        self._latest_telemetry: dict[str, Any] | None = None
        self._latest_ai: dict[str, Any] | None = None
        self._latest_estop: dict[str, Any] | None = None
        self._estop_retry_task: asyncio.Task[None] | None = None
        self._estop_unconfirmed_active: bool = False
        self._subscribers: set[asyncio.Queue[dict[str, Any]]] = set()
        self._last_ws_broadcast: float = 0.0
        self._sim_task: asyncio.Task[None] | None = None
        self._started = False

        if self._sim is not None:
            self._latest_telemetry = self._sim.get_telemetry()
            self._latest_ai = self._sim.get_ai_status()
            self._latest_estop = self._sim.get_estop_state()

    @property
    def is_demo(self) -> bool:
        return self.mode == "demo" and self._sim is not None

    @property
    def source(self) -> str:
        return "simulated" if self.mode == "demo" else "hardware"

    def hardware_profile_flags(self) -> dict[str, bool]:
        settings = get_settings()
        if self.mode == "demo":
            # Demo mode showcases solar charging, pump sensing, weeder current & PWM cleanly;
            # GPS and BMS health remain OFF to demonstrate honest "Not available" UI states.
            return {
                "gps_enabled": False,
                "bms_enabled": False,
                "solar_current_enabled": True,
                "pump_feedback_enabled": True,
                "weeder_current_enabled": True,
                "spray_pwm_enabled": True,
            }
        return settings.default_hardware_profile

    def connection_triad(self) -> dict[str, str]:
        if self._sim is None:
            return {
                "app_to_server": "connected",
                "server_to_esp32": "disconnected",
                "server_to_pi": "disconnected",
            }
        return {
            "app_to_server": "connected",
            "server_to_esp32": "disconnected" if self._sim.faults.connection_loss else "connected",
            "server_to_pi": "stale" if self._sim.faults.ai_failure else "connected",
        }

    def start_background_loop(self) -> None:
        if self._started:
            return
        self._started = True
        try:
            loop = asyncio.get_running_loop()
            self._sim_task = loop.create_task(self._tick_loop())
        except RuntimeError:
            self._started = False

    async def stop_background_loop(self) -> None:
        self._started = False
        if self._estop_retry_task and not self._estop_retry_task.done():
            self._estop_retry_task.cancel()
        if self._sim_task and not self._sim_task.done():
            self._sim_task.cancel()

    async def _tick_loop(self) -> None:
        while self._started:
            try:
                if self._sim is not None:
                    events: list[dict[str, Any]] = []
                    with self._lock:
                        self._sim.tick()
                        if not self._sim.faults.connection_loss:
                            tel = self._sim.get_telemetry()
                            validate_contract("telemetry", tel)
                            self._latest_telemetry = tel
                        ai = self._sim.get_ai_status()
                        self._latest_ai = ai
                        if not self._sim.faults.unconfirmed_estop:
                            est = self._sim.get_estop_state()
                            validate_contract("estop_state", est)
                            self._latest_estop = est
                        if self._sim.pending_events:
                            events = list(self._sim.pending_events)
                            self._sim.pending_events.clear()

                    payload = {
                        "type": "state_tick",
                        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                        "connections": self.connection_triad(),
                        "telemetry": self._latest_telemetry,
                        "ai_status": self._latest_ai,
                        "estop_state": self._latest_estop,
                        "control_lock": control_lock_manager.get(self.robot_id),
                        "events": events,
                        "estop_unconfirmed_retrying": self._estop_unconfirmed_active,
                    }
                    await self.broadcast(payload)
            except asyncio.CancelledError:
                break
            except Exception:
                pass
            await asyncio.sleep(0.3)

    def subscribe(self) -> asyncio.Queue[dict[str, Any]]:
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=32)
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue[dict[str, Any]]) -> None:
        self._subscribers.discard(q)

    async def broadcast(self, message: dict[str, Any]) -> None:
        for q in list(self._subscribers):
            if q.full():
                try:
                    q.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                q.put_nowait(message)
            except asyncio.QueueFull:
                pass

    def get_snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "operating_mode": self.mode,
                "source": self.source,
                "robot_id": self.robot_id,
                "connections": self.connection_triad(),
                "hardware_profile": self.hardware_profile_flags(),
                "telemetry": dict(self._latest_telemetry) if self._latest_telemetry else None,
                "ai_status": dict(self._latest_ai) if self._latest_ai else None,
                "estop_state": dict(self._latest_estop) if self._latest_estop else None,
                "control_lock": control_lock_manager.get(self.robot_id),
                "estop_unconfirmed_retrying": self._estop_unconfirmed_active,
                "faults": self._sim.faults.as_dict() if self._sim else None,
            }

    def send_command(self, cmd_type: str, params: dict[str, Any], ttl_ms: int = 2000) -> tuple[dict[str, Any], dict[str, Any]]:
        """Build a contract-validated envelope and execute via active transport."""
        with self._lock:
            self._seq += 1
            uptime = self._sim.uptime_ms if self._sim else 0
            envelope = {
                "schema_version": "1.0.0",
                "command_id": str(uuid.uuid4()),
                "session_id": self._session_id,
                "sequence": self._seq,
                "type": cmd_type,
                "params": params,
                "ttl_ms": ttl_ms,
                "robot_uptime_ms": uptime,
                "source": self.source,
            }
            validate_contract("cmd", envelope)

            if self._sim is None:
                ack = {
                    "schema_version": "1.0.0",
                    "command_id": envelope["command_id"],
                    "session_id": envelope["session_id"],
                    "sequence": envelope["sequence"],
                    "lifecycle": "REJECTED",
                    "reason": "Robot transport offline (hardware MQTT broker not connected).",
                    "robot_uptime_ms": 0,
                    "source": self.source,
                }
                return envelope, ack

            ack = self._sim.handle_command(envelope)
            validate_contract("cmd_ack", ack)
            if not self._sim.faults.connection_loss:
                self._latest_telemetry = self._sim.get_telemetry()
            self._latest_ai = self._sim.get_ai_status()
            if not self._sim.faults.unconfirmed_estop:
                self._latest_estop = self._sim.get_estop_state()
            return envelope, ack

    def trigger_estop(self) -> dict[str, Any]:
        """One-tap E-stop: returns CONFIRMED only when robot reports latched state."""
        with self._lock:
            if self._sim is None:
                return {
                    "state": "NOT_SENT_OFFLINE",
                    "confirmed": False,
                    "message": "Emergency stop command could not be sent: robot link is offline.",
                    "guidance": "Press the physical stop button on the robot.",
                }
            if self._sim.faults.connection_loss:
                return {
                    "state": "NOT_SENT_OFFLINE",
                    "confirmed": False,
                    "message": "Emergency stop command could not be sent: ESP32 link lost.",
                    "guidance": "Press the physical stop button on the robot.",
                }

            result = self._sim.trigger_estop(source="software")
            if result is None:
                self._estop_unconfirmed_active = True
                return {
                    "state": "NOT_CONFIRMED",
                    "confirmed": False,
                    "message": "NOT CONFIRMED after 1.0 s — retrying continuously while unconfirmed.",
                    "guidance": "Press the physical stop button on the robot.",
                }
            validate_contract("estop_state", result)
            self._latest_estop = result
            self._latest_telemetry = self._sim.get_telemetry()
            self._estop_unconfirmed_active = False
            return {
                "state": "CONFIRMED",
                "confirmed": True,
                "message": "Emergency stop CONFIRMED by robot controller (all outputs latched OFF).",
                "guidance": "Release physical stop (if pressed) and clear any faults before using Reset E-Stop.",
            }

    def set_fault(self, name: str, active: bool) -> dict[str, bool]:
        with self._lock:
            if self._sim is None:
                raise RuntimeError("Fault injection is only available in DEMO MODE.")
            faults = self._sim.set_fault(name, active)
            if name == "unconfirmed_estop" and not active:
                self._estop_unconfirmed_active = False
                self._latest_estop = self._sim.get_estop_state()
            if not self._sim.faults.connection_loss:
                self._latest_telemetry = self._sim.get_telemetry()
            self._latest_ai = self._sim.get_ai_status()
            return faults

    def get_faults(self) -> dict[str, bool]:
        with self._lock:
            if self._sim is None:
                raise RuntimeError("Fault injection is only available in DEMO MODE.")
            return self._sim.faults.as_dict()

    def render_camera_jpeg(self) -> bytes | None:
        with self._lock:
            if self._sim is None:
                return None
            return render_simulated_frame_jpeg(self._sim)

    def switch_mode(self, target_mode: str) -> tuple[bool, str]:
        """Switch demo <-> hardware only when robot is confirmed stopped; wipes all live state."""
        with self._lock:
            if target_mode == self.mode:
                return True, f"Already in {target_mode} mode."
            if self._sim is not None:
                if self._sim.robot_mode not in ("IDLE", "ESTOPPED") or abs(self._sim.speed_mps) > 0.01 or self._sim.pump_commanded or self._sim.weeder_commanded:
                    return False, "Robot must be stopped (IDLE or ESTOPPED with pump and weeder OFF) before switching modes."
            self.mode = target_mode
            self._session_id = str(uuid.uuid4())
            self._seq = 0
            control_lock_manager.clear_robot(self.robot_id)
            self._estop_unconfirmed_active = False
            if target_mode == "demo":
                self._sim = AgriGuardianSimulator(robot_id=self.robot_id)
                self._latest_telemetry = self._sim.get_telemetry()
                self._latest_ai = self._sim.get_ai_status()
                self._latest_estop = self._sim.get_estop_state()
            else:
                self._sim = None
                self._latest_telemetry = None
                self._latest_ai = None
                self._latest_estop = None
            return True, f"Switched to {target_mode.upper()} mode and cleared live state."

    def reset_for_tests(self, mode: str = "demo") -> None:
        with self._lock:
            self.mode = mode
            self._session_id = str(uuid.uuid4())
            self._seq = 0
            self._estop_unconfirmed_active = False
            control_lock_manager.clear_robot(self.robot_id)
            if mode == "demo":
                self._sim = AgriGuardianSimulator(robot_id=self.robot_id)
                self._latest_telemetry = self._sim.get_telemetry()
                self._latest_ai = self._sim.get_ai_status()
                self._latest_estop = self._sim.get_estop_state()
            else:
                self._sim = None
                self._latest_telemetry = None
                self._latest_ai = None
                self._latest_estop = None


runtime = RobotRuntime()
