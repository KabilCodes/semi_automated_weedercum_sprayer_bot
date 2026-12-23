from __future__ import annotations

import math
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class FaultFlags:
    connection_loss: bool = False
    low_battery: bool = False
    empty_tank: bool = False
    obstacle: bool = False
    person_detected: bool = False
    actuator_fault: bool = False
    unconfirmed_estop: bool = False
    ai_failure: bool = False

    def as_dict(self) -> dict[str, bool]:
        return {
            "connection_loss": self.connection_loss,
            "low_battery": self.low_battery,
            "empty_tank": self.empty_tank,
            "obstacle": self.obstacle,
            "person_detected": self.person_detected,
            "actuator_fault": self.actuator_fault,
            "unconfirmed_estop": self.unconfirmed_estop,
            "ai_failure": self.ai_failure,
        }


@dataclass
class SimSettings:
    low_battery_pct: float = 30.0
    critical_battery_pct: float = 15.0
    low_tank_pct: float = 15.0
    obstacle_stop_cm: float = 60.0
    max_tilt_deg: float = 18.0
    max_spray_run_s: int = 120
    clearance_min_mm: float = 300.0
    clearance_max_mm: float = 450.0
    clearance_tolerance_mm: float = 15.0
    detection_conf_threshold: float = 0.55


@dataclass
class AgriGuardianSimulator:
    """In-process physics + safety state machine mirror matching requested demo defaults."""

    robot_id: str = "agri-01"
    boot_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    start_monotonic: float = field(default_factory=time.monotonic)
    last_tick_monotonic: float = field(default_factory=time.monotonic)

    # Requested starting values: battery 78%, solar charging, tank 14/20 L, clearance 375 mm, speed 0, IDLE
    robot_mode: str = "IDLE"
    estop_latched: bool = False
    estop_trigger_source: str | None = None
    physical_button_pressed: bool = False
    rc_override: bool = False

    battery_pct: float = 78.0
    battery_v: float = 25.8
    battery_charging: bool = True
    solar_w: float = 148.0
    tank_capacity_liters: float = 20.0
    tank_liters: float = 14.0

    clearance_mm: float = 375.0
    target_clearance_mm: float = 375.0
    clearance_moving: bool = False
    clearance_auto_terrain: bool = False
    actuators_mm: dict[str, float] = field(
        default_factory=lambda: {"fl": 375.0, "fr": 375.0, "rl": 375.0, "rr": 375.0}
    )
    actuator_faults: dict[str, str | None] = field(
        default_factory=lambda: {"fl": None, "fr": None, "rl": None, "rr": None}
    )

    speed_mps: float = 0.0
    cmd_linear: float = 0.0
    cmd_angular: float = 0.0
    angular_rps: float = 0.0

    pump_commanded: bool = False
    spray_mode: str = "manual"
    spray_pwm_pct: float = 100.0
    spray_run_elapsed_s: float = 0.0

    weeder_commanded: bool = False
    weeder_mode: str = "manual"
    weeder_actions_session: int = 0
    weeder_verified_session: int = 0

    tilt_roll_deg: float = 0.6
    tilt_pitch_deg: float = 0.4
    obstacles_cm: dict[str, float | None] = field(
        default_factory=lambda: {"front": 240.0, "rear": 260.0, "left": 180.0, "right": 185.0}
    )
    active_faults: list[str] = field(default_factory=list)

    # Anti-replay state (mirrors ESP32 rules)
    session_id: str | None = None
    last_sequence: int = 0
    recent_cmd_ids: deque[str] = field(default_factory=lambda: deque(maxlen=64))
    last_heartbeat_monotonic: float = field(default_factory=time.monotonic)
    heartbeat_timeout_s: float = 0.6

    # AI simulation state
    ai_fps: float = 12.0
    last_ai_frame_monotonic: float = field(default_factory=time.monotonic)
    weed_model_loaded: bool = True
    safety_model_loaded: bool = True
    frame_counter: int = 0
    live_detections: list[dict[str, Any]] = field(default_factory=list)

    settings: SimSettings = field(default_factory=SimSettings)
    faults: FaultFlags = field(default_factory=FaultFlags)
    pending_events: list[dict[str, Any]] = field(default_factory=list)

    @property
    def uptime_ms(self) -> int:
        return max(0, int((time.monotonic() - self.start_monotonic) * 1000))

    @property
    def tank_pct(self) -> float:
        return round((self.tank_liters / self.tank_capacity_liters) * 100.0, 1)

    def _emit_event(self, code: str, severity: str, message: str) -> None:
        self.pending_events.append(
            {
                "code": code,
                "severity": severity,
                "message": message,
                "timestamp_utc": _utc_iso(),
                "source": "simulated",
            }
        )

    def stop_all_outputs(self, reason: str | None = None) -> None:
        self.cmd_linear = 0.0
        self.cmd_angular = 0.0
        self.speed_mps = 0.0
        self.angular_rps = 0.0
        self.pump_commanded = False
        self.spray_run_elapsed_s = 0.0
        self.weeder_commanded = False
        self.clearance_moving = False
        if reason:
            self._emit_event("OUTPUTS_STOPPED", "warning", reason)

    def set_fault(self, name: str, active: bool) -> dict[str, bool]:
        if not hasattr(self.faults, name):
            raise ValueError(f"Unknown fault scenario: {name}")
        setattr(self.faults, name, active)

        if name == "low_battery":
            if active:
                self.battery_pct = 12.0
                self.battery_v = 22.8
                self.battery_charging = False
                self.solar_w = 0.0
                if self.pump_commanded or self.weeder_commanded or self.robot_mode == "AUTO":
                    self.stop_all_outputs("Critical battery (12%) — pump/weeder stopped and AUTO blocked.")
                    if not self.estop_latched:
                        self.robot_mode = "IDLE"
                self._emit_event("BATTERY_CRITICAL", "critical", "Simulated critical battery fault injected (12%).")
            else:
                self.battery_pct = 78.0
                self.battery_v = 25.8
                self.battery_charging = True
                self.solar_w = 148.0

        elif name == "empty_tank":
            if active:
                self.tank_liters = 0.0
                if self.pump_commanded:
                    self.pump_commanded = False
                    self.spray_run_elapsed_s = 0.0
                self._emit_event("TANK_EMPTY", "warning", "Simulated empty tank injected (0 / 20 L). Spray blocked.")
            else:
                self.tank_liters = 14.0

        elif name == "obstacle":
            self.obstacles_cm["front"] = 32.0 if active else 240.0
            if active and self.cmd_linear > 0:
                self.cmd_linear = 0.0
                self.speed_mps = 0.0
                self._emit_event("OBSTACLE_STOP", "warning", "Front obstacle at 32 cm — forward motion halted.")

        elif name == "person_detected":
            if active:
                if self.pump_commanded or self.weeder_commanded:
                    self.pump_commanded = False
                    self.weeder_commanded = False
                    self.spray_run_elapsed_s = 0.0
                    self._emit_event("PERSON_INTERLOCK", "critical", "Person detected — sprayer and weeder stopped.")
            self._emit_event(
                "PERSON_DETECTED" if active else "PERSON_CLEARED",
                "critical" if active else "info",
                "Person entered camera safety zone." if active else "Camera safety zone cleared.",
            )

        elif name == "actuator_fault":
            if active:
                self.actuator_faults["fr"] = "LIMIT_MISMATCH"
                self.clearance_moving = False
                if "ACTUATOR_FR_FAULT" not in self.active_faults:
                    self.active_faults.append("ACTUATOR_FR_FAULT")
                if not self.estop_latched:
                    self.stop_all_outputs("Front-right height actuator fault — robot entered FAULT state.")
                    self.robot_mode = "FAULT"
            else:
                self.actuator_faults["fr"] = None
                self.active_faults = [f for f in self.active_faults if f != "ACTUATOR_FR_FAULT"]
                if self.robot_mode == "FAULT" and not self.active_faults and not self.estop_latched:
                    self.robot_mode = "IDLE"

        elif name == "ai_failure":
            if active:
                self.ai_fps = 0.0
                if self.robot_mode == "AUTO" or (self.spray_mode == "auto" and self.pump_commanded) or (
                    self.weeder_mode == "auto" and self.weeder_commanded
                ):
                    self.pump_commanded = False
                    self.weeder_commanded = False
                    self.robot_mode = "IDLE" if not self.estop_latched else self.robot_mode
                    self._emit_event("AI_FAILURE", "critical", "AI frame stream failed — AUTO spray/weeder disabled.")
            else:
                self.ai_fps = 12.0
                self.last_ai_frame_monotonic = time.monotonic()

        elif name == "connection_loss":
            if active:
                self.stop_all_outputs("ESP32 link lost — autonomous safety stop executed.")
                if not self.estop_latched and self.robot_mode != "FAULT":
                    self.robot_mode = "IDLE"

        elif name == "unconfirmed_estop":
            self._emit_event(
                "SIM_UNCONFIRMED_ESTOP",
                "warning",
                "Simulated dropped E-Stop confirmation enabled."
                if active
                else "Simulated dropped E-Stop confirmation cleared.",
            )

        return self.faults.as_dict()

    def trigger_estop(self, source: str = "software") -> dict[str, Any] | None:
        """Latch E-Stop immediately. Returns None if unconfirmed_estop fault drops the ack."""
        self.estop_latched = True
        self.estop_trigger_source = source
        self.robot_mode = "ESTOPPED"
        self.stop_all_outputs("Emergency stop latched — all outputs forced OFF.")
        if self.faults.unconfirmed_estop:
            return None
        return self.get_estop_state()

    def get_estop_state(self) -> dict[str, Any]:
        return {
            "schema_version": "1.0.0",
            "robot_id": self.robot_id,
            "latched": self.estop_latched,
            "trigger_source": self.estop_trigger_source,
            "physical_button_pressed": self.physical_button_pressed,
            "active_faults": list(self.active_faults),
            "robot_uptime_ms": self.uptime_ms,
            "source": "simulated",
        }

    def tick(self) -> None:
        now = time.monotonic()
        dt = min(0.5, max(0.0, now - self.last_tick_monotonic))
        self.last_tick_monotonic = now

        # Watchdog: stop motion/tools if heartbeat missing while actively moving in MANUAL
        if self.robot_mode == "MANUAL" and (now - self.last_heartbeat_monotonic) > self.heartbeat_timeout_s:
            if abs(self.cmd_linear) > 0 or abs(self.cmd_angular) > 0:
                self.cmd_linear = 0.0
                self.cmd_angular = 0.0
                self.speed_mps = 0.0
                self.angular_rps = 0.0
                self._emit_event("HEARTBEAT_TIMEOUT", "warning", "Control heartbeat lost (>600 ms) — motion stopped.")

        # Smooth drive speed tracking + obstacle stop
        target_lin = self.cmd_linear
        front_obs = self.obstacles_cm.get("front")
        rear_obs = self.obstacles_cm.get("rear")
        if target_lin > 0 and front_obs is not None and front_obs <= self.settings.obstacle_stop_cm:
            target_lin = 0.0
            self.cmd_linear = 0.0
        if target_lin < 0 and rear_obs is not None and rear_obs <= self.settings.obstacle_stop_cm:
            target_lin = 0.0
            self.cmd_linear = 0.0

        self.speed_mps += (target_lin - self.speed_mps) * min(1.0, dt * 6.0)
        if abs(self.speed_mps) < 0.01:
            self.speed_mps = 0.0
        self.angular_rps = self.cmd_angular

        # Gradual synchronized clearance actuators (only if stationary & weeder OFF & no fault)
        if self.clearance_moving and not self.estop_latched and self.robot_mode != "FAULT":
            if abs(self.speed_mps) > 0.02 or self.weeder_commanded:
                self.clearance_moving = False
                self._emit_event("CLEARANCE_ABORTED", "warning", "Clearance stopped because robot moved or weeder started.")
            else:
                step = 18.0 * dt  # 18 mm/s smooth lift
                done = True
                for key in ("fl", "fr", "rl", "rr"):
                    diff = self.target_clearance_mm - self.actuators_mm[key]
                    if abs(diff) > 0.5:
                        done = False
                        self.actuators_mm[key] += math.copysign(min(abs(diff), step), diff)
                    else:
                        self.actuators_mm[key] = self.target_clearance_mm
                self.clearance_mm = round(sum(self.actuators_mm.values()) / 4.0, 1)
                if done:
                    self.clearance_moving = False

        # Tank consumption & max spray run timer
        if self.pump_commanded:
            self.spray_run_elapsed_s += dt
            flow_lps = 0.028 * (self.spray_pwm_pct / 100.0)  # ~1.7 L/min simulated flow
            self.tank_liters = max(0.0, self.tank_liters - flow_lps * dt)
            if self.tank_pct <= self.settings.low_tank_pct or self.tank_liters <= 0.0:
                self.pump_commanded = False
                self.spray_run_elapsed_s = 0.0
                self._emit_event("TANK_LOW_STOP", "warning", "Pump stopped — tank reached low/empty threshold.")
            elif self.spray_run_elapsed_s >= self.settings.max_spray_run_s:
                self.pump_commanded = False
                self.spray_run_elapsed_s = 0.0
                self._emit_event("SPRAY_MAX_RUN", "warning", "Pump stopped — maximum continuous run time reached.")
        else:
            self.spray_run_elapsed_s = 0.0

        # Battery & solar dynamics (stays right around 78% initially during idle demo)
        if not self.faults.low_battery:
            draw_w = 18.0
            if abs(self.speed_mps) > 0.05:
                draw_w += 95.0 * abs(self.speed_mps)
            if self.pump_commanded:
                draw_w += 42.0
            if self.weeder_commanded:
                draw_w += 110.0
            if self.clearance_moving:
                draw_w += 38.0
            net_w = self.solar_w - draw_w
            # Gentle charge/discharge rate (1000 Wh pack approx)
            self.battery_pct = max(5.0, min(100.0, self.battery_pct + (net_w / 1000.0) * (dt / 3.6)))
            self.battery_v = round(21.6 + (self.battery_pct / 100.0) * 5.4, 2)
            self.battery_charging = net_w > 0

        # Simulated AI detection updates (unless AI failure injected)
        if not self.faults.ai_failure:
            self.last_ai_frame_monotonic = now
            self.frame_counter += 1
            t = now
            shift = math.sin(t * 0.7) * 0.08
            dets: list[dict[str, Any]] = [
                {
                    "id": f"sim-crop-{self.frame_counter % 10}",
                    "class_label": "crop_row",
                    "category": "crop",
                    "confidence": 0.91,
                    "bbox": {"x": 0.14 + shift * 0.3, "y": 0.32, "w": 0.18, "h": 0.28},
                    "in_spray_zone": False,
                    "in_weeder_zone": False,
                },
                {
                    "id": f"sim-weed-{self.frame_counter % 10}",
                    "class_label": "broadleaf_weed",
                    "category": "weed",
                    "confidence": round(0.76 + 0.08 * math.sin(t * 0.4), 2),
                    "bbox": {"x": 0.48 + shift, "y": 0.56, "w": 0.16, "h": 0.18},
                    "in_spray_zone": True,
                    "in_weeder_zone": True,
                },
            ]
            if self.faults.person_detected:
                dets.append(
                    {
                        "id": "sim-person-alert",
                        "class_label": "person",
                        "category": "person",
                        "confidence": 0.94,
                        "bbox": {"x": 0.68, "y": 0.18, "w": 0.20, "h": 0.62},
                        "in_spray_zone": True,
                        "in_weeder_zone": True,
                    }
                )
            self.live_detections = dets
            if self.weeder_commanded and self.frame_counter % 18 == 0:
                self.weeder_actions_session += 1
                if self.frame_counter % 36 == 0:
                    self.weeder_verified_session += 1
        else:
            self.live_detections = []

    def _reject(self, cmd: dict[str, Any], reason: str) -> dict[str, Any]:
        return {
            "schema_version": "1.0.0",
            "command_id": cmd["command_id"],
            "session_id": cmd["session_id"],
            "sequence": cmd["sequence"],
            "lifecycle": "REJECTED",
            "reason": reason,
            "robot_uptime_ms": self.uptime_ms,
            "source": "simulated",
        }

    def _complete(self, cmd: dict[str, Any], reason: str | None = None) -> dict[str, Any]:
        return {
            "schema_version": "1.0.0",
            "command_id": cmd["command_id"],
            "session_id": cmd["session_id"],
            "sequence": cmd["sequence"],
            "lifecycle": "COMPLETED",
            "reason": reason,
            "robot_uptime_ms": self.uptime_ms,
            "source": "simulated",
        }

    def handle_command(self, cmd: dict[str, Any]) -> dict[str, Any]:
        """Validate anti-replay + all safety interlocks just like ESP32 firmware."""
        if self.faults.connection_loss:
            return self._reject(cmd, "ESP32 link disconnected.")

        cmd_id = cmd["command_id"]
        session_id = cmd["session_id"]
        seq = int(cmd["sequence"])
        cmd_type = cmd["type"]
        params = cmd.get("params") or {}

        # Anti-replay checks
        if cmd_id in self.recent_cmd_ids:
            return self._reject(cmd, "DUPLICATE_COMMAND: command_id already processed.")
        self.recent_cmd_ids.append(cmd_id)

        uptime = self.uptime_ms
        if cmd["robot_uptime_ms"] > uptime + 50:
            return self._reject(cmd, "UPTIME_MISMATCH: command from stale boot epoch.")
        if (uptime - cmd["robot_uptime_ms"]) > int(cmd["ttl_ms"]):
            return self._reject(cmd, "EXPIRED: command TTL exceeded.")

        if cmd_type == "SESSION_OPEN":
            self.session_id = session_id
            self.last_sequence = seq
            self.last_heartbeat_monotonic = time.monotonic()
            return self._complete(cmd, "Session opened.")

        if self.session_id is not None and session_id != self.session_id:
            self.session_id = session_id
            self.last_sequence = 0
        if seq <= self.last_sequence:
            return self._reject(cmd, "OUT_OF_ORDER: sequence must strictly increase.")
        self.last_sequence = seq

        if cmd_type == "HEARTBEAT":
            self.last_heartbeat_monotonic = time.monotonic()
            return self._complete(cmd)

        if cmd_type == "STOP_MOTION":
            self.stop_all_outputs("Operator stop requested.")
            if not self.estop_latched and self.robot_mode != "FAULT":
                self.robot_mode = "IDLE"
            return self._complete(cmd, "All motion and tools stopped.")

        if cmd_type == "ESTOP_RESET":
            if not params.get("confirmed"):
                return self._reject(cmd, "Reset requires explicit confirmation.")
            if self.physical_button_pressed:
                return self._reject(cmd, "Physical emergency stop button is still pressed.")
            if self.active_faults:
                return self._reject(cmd, f"Active faults must clear first: {', '.join(self.active_faults)}")
            self.estop_latched = False
            self.estop_trigger_source = None
            self.robot_mode = "IDLE"
            self.stop_all_outputs()
            self._emit_event("ESTOP_RESET", "info", "Emergency stop reset — robot returned to IDLE (all outputs OFF).")
            return self._complete(cmd, "E-Stop reset; robot is IDLE with all outputs OFF.")

        if self.estop_latched:
            return self._reject(cmd, "Blocked: Emergency stop is latched.")
        if self.robot_mode == "FAULT":
            return self._reject(cmd, f"Blocked: Robot is in FAULT ({', '.join(self.active_faults)}).")

        if cmd_type == "SET_MODE":
            target_mode = params.get("mode")
            if target_mode == "IDLE":
                self.stop_all_outputs()
                self.robot_mode = "IDLE"
                return self._complete(cmd, "Robot set to IDLE.")
            if target_mode == "MANUAL":
                self.robot_mode = "MANUAL"
                self.last_heartbeat_monotonic = time.monotonic()
                return self._complete(cmd, "Robot set to MANUAL.")
            if target_mode == "AUTO":
                if not params.get("confirmed"):
                    return self._reject(cmd, "Enabling AUTO mode requires confirmation.")
                if self.battery_pct <= self.settings.critical_battery_pct:
                    return self._reject(cmd, "Blocked: Battery at critical level (<=15%).")
                if self.faults.ai_failure or not self.weed_model_loaded:
                    return self._reject(cmd, "Blocked: Valid AI weed model and live frames required for AUTO.")
                if self.faults.person_detected:
                    return self._reject(cmd, "Blocked: Person detected in safety zone.")
                self.robot_mode = "AUTO"
                return self._complete(cmd, "Robot entered AUTO mode.")
            return self._reject(cmd, f"Unsupported mode: {target_mode}")

        if cmd_type == "DRIVE_SET":
            linear = max(-1.0, min(1.0, float(params.get("linear", 0.0))))
            angular = max(-1.0, min(1.0, float(params.get("angular", 0.0))))
            if linear > 0 and self.obstacles_cm.get("front") is not None and self.obstacles_cm["front"] <= self.settings.obstacle_stop_cm:
                return self._reject(cmd, f"Blocked: Front obstacle at {self.obstacles_cm['front']:.0f} cm.")
            if linear < 0 and self.obstacles_cm.get("rear") is not None and self.obstacles_cm["rear"] <= self.settings.obstacle_stop_cm:
                return self._reject(cmd, f"Blocked: Rear obstacle at {self.obstacles_cm['rear']:.0f} cm.")
            if self.clearance_moving and (abs(linear) > 0 or abs(angular) > 0):
                return self._reject(cmd, "Blocked: Wait until ground clearance adjustment stops.")
            # Manual input immediately exits AUTO mode (priority rule #10)
            if self.robot_mode == "AUTO" and (abs(linear) > 0 or abs(angular) > 0):
                self.robot_mode = "MANUAL"
            elif self.robot_mode == "IDLE" and (abs(linear) > 0 or abs(angular) > 0):
                self.robot_mode = "MANUAL"
            self.cmd_linear = linear
            self.cmd_angular = angular
            self.last_heartbeat_monotonic = time.monotonic()
            return self._complete(cmd)

        if cmd_type == "SPRAY_SET":
            mode = params.get("mode", self.spray_mode)
            enabled = bool(params.get("enabled", False))
            pwm = params.get("pwm_pct")
            if pwm is not None:
                self.spray_pwm_pct = max(10.0, min(100.0, float(pwm)))
            if not enabled:
                self.pump_commanded = False
                self.spray_run_elapsed_s = 0.0
                self.spray_mode = mode
                return self._complete(cmd, "Sprayer turned OFF.")
            if mode == "manual" and not params.get("confirmed"):
                return self._reject(cmd, "Starting manual spray requires confirmation.")
            if mode == "auto" and not params.get("confirmed"):
                return self._reject(cmd, "Enabling AUTO spray requires confirmation.")
            if self.battery_pct <= self.settings.critical_battery_pct:
                return self._reject(cmd, "Blocked: Critical battery level (<=15%).")
            if self.tank_pct <= self.settings.low_tank_pct or self.tank_liters <= 0.0:
                return self._reject(cmd, f"Blocked: Tank level low/empty ({self.tank_liters:.1f} L).")
            if self.faults.person_detected:
                return self._reject(cmd, "Blocked: Person detected in camera safety zone.")
            if abs(self.tilt_roll_deg) > self.settings.max_tilt_deg or abs(self.tilt_pitch_deg) > self.settings.max_tilt_deg:
                return self._reject(cmd, "Blocked: Excessive chassis tilt.")
            if mode == "auto":
                if self.faults.ai_failure or not self.weed_model_loaded:
                    return self._reject(cmd, "Blocked: AI weed stream offline or no weed model loaded.")
                has_zone_weed = any(
                    d["category"] == "weed" and d["in_spray_zone"] and d["confidence"] >= self.settings.detection_conf_threshold
                    for d in self.live_detections
                )
                if not has_zone_weed:
                    return self._reject(cmd, "Blocked: No fresh weed detection inside calibrated spray zone.")
            self.spray_mode = mode
            self.pump_commanded = True
            return self._complete(cmd, f"Sprayer ON ({mode}).")

        if cmd_type == "WEEDER_SET":
            mode = params.get("mode", self.weeder_mode)
            enabled = bool(params.get("enabled", False))
            if not enabled:
                self.weeder_commanded = False
                self.weeder_mode = mode
                return self._complete(cmd, "Weeder turned OFF.")
            if not params.get("confirmed"):
                return self._reject(cmd, "Starting the mechanical weeder requires confirmation.")
            if self.battery_pct <= self.settings.critical_battery_pct:
                return self._reject(cmd, "Blocked: Critical battery level (<=15%).")
            if self.faults.person_detected:
                return self._reject(cmd, "Blocked: Person detected in safety zone.")
            if abs(self.tilt_roll_deg) > self.settings.max_tilt_deg or abs(self.tilt_pitch_deg) > self.settings.max_tilt_deg:
                return self._reject(cmd, "Blocked: Excessive chassis tilt.")
            if self.clearance_moving:
                return self._reject(cmd, "Blocked: Clearance adjustment is in progress.")
            if mode == "auto" and (self.faults.ai_failure or not self.weed_model_loaded):
                return self._reject(cmd, "Blocked: AI weed stream offline.")
            self.weeder_mode = mode
            self.weeder_commanded = True
            return self._complete(cmd, f"Weeder ON ({mode}).")

        if cmd_type == "CLEARANCE_SET":
            target = float(params.get("target_mm", self.clearance_mm))
            if target < self.settings.clearance_min_mm or target > self.settings.clearance_max_mm:
                return self._reject(
                    cmd,
                    f"Blocked: Clearance must stay within {self.settings.clearance_min_mm:.0f}–{self.settings.clearance_max_mm:.0f} mm.",
                )
            if abs(self.speed_mps) > 0.02:
                return self._reject(cmd, "Blocked: Stop the robot before adjusting ground clearance.")
            if self.weeder_commanded:
                return self._reject(cmd, "Blocked: Turn off the mechanical weeder before adjusting clearance.")
            if abs(target - self.clearance_mm) > 30.0 and not params.get("confirmed"):
                return self._reject(cmd, "Large clearance change (>30 mm) requires confirmation.")
            self.target_clearance_mm = target
            self.clearance_moving = True
            return self._complete(cmd, f"Adjusting clearance smoothly to {target:.0f} mm.")

        if cmd_type == "CLEARANCE_AUTO_SET":
            self.clearance_auto_terrain = bool(params.get("enabled", False))
            return self._complete(cmd, f"Auto terrain mode {'enabled' if self.clearance_auto_terrain else 'disabled'}.")

        if cmd_type == "CALIBRATE_RUN":
            if not params.get("confirmed"):
                return self._reject(cmd, "Calibration requires confirmation.")
            if abs(self.speed_mps) > 0.02 or self.pump_commanded or self.weeder_commanded:
                return self._reject(cmd, "Stop motion, pump, and weeder before calibration.")
            subsystem = params.get("subsystem", "unknown")
            self._emit_event("CALIBRATION_OK", "info", f"Simulated calibration completed for {subsystem}.")
            return self._complete(cmd, f"Calibration completed for {subsystem} (simulated).")

        if cmd_type == "CONFIG_UPDATE":
            if "detection_conf_threshold" in params:
                self.settings.detection_conf_threshold = max(0.1, min(0.95, float(params["detection_conf_threshold"])))
            if "low_battery_pct" in params:
                self.settings.low_battery_pct = float(params["low_battery_pct"])
            if "critical_battery_pct" in params:
                self.settings.critical_battery_pct = float(params["critical_battery_pct"])
            if "obstacle_stop_cm" in params:
                self.settings.obstacle_stop_cm = max(20.0, float(params["obstacle_stop_cm"]))
            if "max_spray_run_s" in params:
                self.settings.max_spray_run_s = max(10, int(params["max_spray_run_s"]))
            return self._complete(cmd, "Configuration updated.")

        return self._reject(cmd, f"Unknown command type: {cmd_type}")

    def get_telemetry(self) -> dict[str, Any]:
        return {
            "schema_version": "1.0.0",
            "robot_id": self.robot_id,
            "source": "simulated",
            "boot_id": self.boot_id,
            "robot_uptime_ms": self.uptime_ms,
            "timestamp_utc": _utc_iso(),
            "robot_mode": self.robot_mode,
            "estop_latched": self.estop_latched,
            "speed_mps": round(self.speed_mps, 2),
            "angular_rps": round(self.angular_rps, 2),
            "clearance_mm": round(self.clearance_mm, 1),
            "target_clearance_mm": round(self.target_clearance_mm, 1),
            "clearance_moving": self.clearance_moving,
            "clearance_auto_terrain": self.clearance_auto_terrain,
            "actuators_mm": {k: round(v, 1) for k, v in self.actuators_mm.items()},
            "actuator_faults": dict(self.actuator_faults),
            "battery_v": round(self.battery_v, 2),
            "battery_pct": round(self.battery_pct, 1),
            "battery_pct_is_estimated": True,
            "battery_pct_method": "24V voltage curve estimate (simulated)",
            "battery_charging": self.battery_charging,
            "solar_w": round(self.solar_w, 1),
            "battery_health_pct": None,  # Not available unless BMS fitted
            "est_runtime_min": round((self.battery_pct / 100.0) * 195.0) if not self.battery_charging else round((self.battery_pct / 100.0) * 320.0),
            "tank_liters": round(self.tank_liters, 2),
            "tank_capacity_liters": self.tank_capacity_liters,
            "tank_pct": self.tank_pct,
            "pump_commanded": self.pump_commanded,
            "pump_sensed": self.pump_commanded,  # Simulated pressure switch matches commanded
            "spray_mode": self.spray_mode,
            "spray_pwm_pct": round(self.spray_pwm_pct, 0),
            "spray_run_elapsed_s": round(self.spray_run_elapsed_s, 1),
            "weeder_commanded": self.weeder_commanded,
            "weeder_mode": self.weeder_mode,
            "weeder_current_a": round(4.8 if self.weeder_commanded else 0.0, 2),
            "weeder_actions_session": self.weeder_actions_session,
            "weeder_verified_session": self.weeder_verified_session,
            "tilt_roll_deg": round(self.tilt_roll_deg, 1),
            "tilt_pitch_deg": round(self.tilt_pitch_deg, 1),
            "obstacles_cm": dict(self.obstacles_cm),
            "sensor_health": {
                "imu": "ok",
                "clearance_sensors": "fault" if self.faults.actuator_fault else "ok",
                "front_obstacle": "warning" if (self.obstacles_cm.get("front") or 999) <= self.settings.obstacle_stop_cm else "ok",
                "rear_obstacle": "ok",
                "tank_sensor": "warning" if self.tank_pct <= self.settings.low_tank_pct else "ok",
                "camera": "fault" if self.faults.ai_failure else "ok",
            },
            "active_faults": list(self.active_faults),
            "gps": None,  # GPS not fitted in default profile
            "rc_override": self.rc_override,
            "person_detected": self.faults.person_detected,
            "fault_injections": self.faults.as_dict(),
        }

    def get_ai_status(self) -> dict[str, Any]:
        return {
            "schema_version": "1.0.0",
            "robot_id": self.robot_id,
            "source": "simulated",
            "online": not self.faults.ai_failure,
            "weed_model_loaded": self.weed_model_loaded and not self.faults.ai_failure,
            "safety_model_loaded": self.safety_model_loaded and not self.faults.ai_failure,
            "model_name": "demo-synthetic-weed-sim" if not self.faults.ai_failure else None,
            "model_version": "1.0.0-sim" if not self.faults.ai_failure else None,
            "fps": self.ai_fps,
            "inference_ms": 28.4 if not self.faults.ai_failure else None,
            "cpu_temp_c": None,  # Honest: no Pi hardware temperature sensor in Windows demo
            "camera_source": "simulated_field",
            "conf_threshold": self.settings.detection_conf_threshold,
            "last_frame_age_ms": 40 if not self.faults.ai_failure else 12500,
            "detections": [
                d for d in self.live_detections if d["category"] == "person" or d["confidence"] >= self.settings.detection_conf_threshold
            ],
        }
