import { create } from "zustand";
import type { LinkState, RobotMode } from "@/lib/types";

export interface LiveDetection {
  id: string;
  class_label: string;
  category: "weed" | "crop" | "person" | "animal" | "other";
  confidence: number;
  bbox: { x: number; y: number; w: number; h: number };
  in_spray_zone: boolean;
  in_weeder_zone: boolean;
}

export interface LiveTelemetry {
  robot_id: string;
  source: "simulated" | "hardware";
  boot_id: string;
  robot_uptime_ms: number;
  timestamp_utc: string;
  robot_mode: RobotMode;
  estop_latched: boolean;
  speed_mps: number;
  angular_rps: number;
  clearance_mm: number;
  target_clearance_mm: number;
  clearance_moving: boolean;
  clearance_auto_terrain: boolean;
  actuators_mm: { fl: number; fr: number; rl: number; rr: number };
  actuator_faults: { fl: string | null; fr: string | null; rl: string | null; rr: string | null };
  battery_v: number | null;
  battery_pct: number | null;
  battery_pct_is_estimated: boolean;
  battery_pct_method: string | null;
  battery_charging: boolean | null;
  solar_w: number | null;
  battery_health_pct: number | null;
  est_runtime_min: number | null;
  tank_liters: number | null;
  tank_capacity_liters: number;
  tank_pct: number | null;
  pump_commanded: boolean;
  pump_sensed: boolean | null;
  spray_mode: "manual" | "auto";
  spray_pwm_pct: number | null;
  spray_run_elapsed_s: number;
  weeder_commanded: boolean;
  weeder_mode: "manual" | "auto";
  weeder_current_a: number | null;
  weeder_actions_session?: number;
  weeder_verified_session?: number;
  tilt_roll_deg: number | null;
  tilt_pitch_deg: number | null;
  obstacles_cm: { front: number | null; rear: number | null; left: number | null; right: number | null };
  sensor_health: Record<string, string>;
  active_faults: string[];
  gps: { lat: number; lon: number } | null;
  rc_override: boolean;
  person_detected: boolean;
  fault_injections?: Record<string, boolean>;
}

export interface LiveAiStatus {
  online: boolean;
  weed_model_loaded: boolean;
  safety_model_loaded: boolean;
  model_name: string | null;
  model_version: string | null;
  fps: number;
  inference_ms: number | null;
  cpu_temp_c: number | null;
  camera_source: string;
  conf_threshold: number;
  last_frame_age_ms: number;
  detections: LiveDetection[];
}

export interface ControlLockHolder {
  user_id: string;
  full_name: string;
  email: string;
  expires_in_s: number;
}

export interface EstopStatePayload {
  latched: boolean;
  trigger_source: "physical" | "software" | "fault" | null;
  physical_button_pressed: boolean;
  active_faults: string[];
  robot_uptime_ms: number;
}

export interface RobotStateSnapshot {
  operating_mode: "demo" | "hardware";
  source: "simulated" | "hardware";
  robot_id: string;
  connections: {
    app_to_server: "connected";
    server_to_esp32: LinkState;
    server_to_pi: LinkState;
  };
  telemetry: LiveTelemetry | null;
  ai_status: LiveAiStatus | null;
  estop_state: EstopStatePayload | null;
  control_lock: ControlLockHolder | null;
  estop_unconfirmed_retrying: boolean;
  faults: Record<string, boolean> | null;
}

export interface CommandFeedback {
  type: string;
  lifecycle: "PENDING" | "COMPLETED" | "REJECTED" | "FAILED" | "TIMED_OUT";
  message: string;
  timestamp: number;
}

interface LiveState {
  wsConnected: boolean;
  connections: { app_to_server: "connected" | "disconnected"; server_to_esp32: LinkState; server_to_pi: LinkState };
  telemetry: LiveTelemetry | null;
  aiStatus: LiveAiStatus | null;
  estopPayload: EstopStatePayload | null;
  controlLock: ControlLockHolder | null;
  faults: Record<string, boolean>;
  lastFeedback: CommandFeedback | null;
  setWsConnected: (connected: boolean) => void;
  applyTick: (payload: Partial<RobotStateSnapshot>) => void;
  setFaults: (faults: Record<string, boolean>) => void;
  setFeedback: (feedback: CommandFeedback | null) => void;
  reset: () => void;
}

export const useLiveStore = create<LiveState>((set) => ({
  wsConnected: false,
  connections: { app_to_server: "connected", server_to_esp32: "disconnected", server_to_pi: "disconnected" },
  telemetry: null,
  aiStatus: null,
  estopPayload: null,
  controlLock: null,
  faults: {},
  lastFeedback: null,
  setWsConnected: (wsConnected) => set({ wsConnected }),
  applyTick: (payload) =>
    set((prev) => ({
      connections: payload.connections ?? prev.connections,
      telemetry: payload.telemetry !== undefined ? payload.telemetry : prev.telemetry,
      aiStatus: payload.ai_status !== undefined ? payload.ai_status : prev.aiStatus,
      estopPayload: payload.estop_state !== undefined ? payload.estop_state : prev.estopPayload,
      controlLock: payload.control_lock !== undefined ? payload.control_lock : prev.controlLock,
      faults: payload.telemetry?.fault_injections ?? payload.faults ?? prev.faults,
    })),
  setFaults: (faults) => set({ faults }),
  setFeedback: (lastFeedback) => set({ lastFeedback }),
  reset: () =>
    set({
      wsConnected: false,
      telemetry: null,
      aiStatus: null,
      estopPayload: null,
      controlLock: null,
      faults: {},
      lastFeedback: null,
    }),
}));
