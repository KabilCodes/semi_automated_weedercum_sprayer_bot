export type UserRole = "admin" | "operator" | "viewer";
export type OperatingMode = "demo" | "hardware";
export type DataSource = "simulated" | "hardware";
export type RobotMode = "IDLE" | "MANUAL" | "AUTO" | "ESTOPPED" | "FAULT";
export type LinkState = "connected" | "disconnected" | "stale";

export interface UserSummary {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface UserAdminView extends UserSummary {
  failed_login_count: number;
  locked_until: string | null;
  updated_at: string;
}

export interface AuditLogView {
  id: number;
  user_id: string | null;
  robot_id: string | null;
  source: DataSource | null;
  action: string;
  command_id: string | null;
  result: string;
  reason: string | null;
  ip_address: string | null;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: UserSummary;
}

export interface ForgotPasswordResponse {
  message: string;
  dev_console_delivery: boolean;
}

export interface HardwareProfileFlags {
  gps_enabled: boolean;
  bms_enabled: boolean;
  solar_current_enabled: boolean;
  pump_feedback_enabled: boolean;
  weeder_current_enabled: boolean;
  spray_pwm_enabled: boolean;
}

export interface HealthResponse {
  status: "ok";
  environment: "development" | "testing" | "production";
  operating_mode: OperatingMode;
  default_robot_id: string;
  robot_name: string;
  robot_reported_mode: RobotMode | null;
  connections: {
    app_to_server: "connected";
    server_to_esp32: LinkState;
    server_to_pi: LinkState;
  };
  hardware_profile: HardwareProfileFlags;
  smtp_configured: boolean;
  phase: number;
}

export interface EstopApiResponse {
  state: "NOT_SENT_OFFLINE" | "REQUESTED" | "CONFIRMED" | "NOT_CONFIRMED";
  confirmed: boolean;
  message: string;
  guidance: string;
}
