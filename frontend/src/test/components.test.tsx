import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { FixedEstop } from "@/components/layout/FixedEstop";
import { ModeBanner } from "@/components/layout/ModeBanner";
import { FreshnessChip } from "@/components/status/FreshnessChip";
import { SourceBadge } from "@/components/status/SourceBadge";
import { StateBadge } from "@/components/status/StateBadge";
import { useAuthStore } from "@/stores/authStore";
import { useSystemStore } from "@/stores/systemStore";

describe("Data honesty status components", () => {
  it("renders non-color-only text labels for StateBadge and SourceBadge", () => {
    render(
      <div>
        <StateBadge tone="danger" label="Fault Active" />
        <SourceBadge source="simulated" />
        <SourceBadge source="hardware" />
      </div>,
    );
    expect(screen.getByText("Fault Active")).toBeInTheDocument();
    expect(screen.getByText("Simulated")).toBeInTheDocument();
    expect(screen.getByText("Hardware")).toBeInTheDocument();
  });

  it("renders No data, Not available, and Stale labels honestly", () => {
    const oldIso = new Date(Date.now() - 10_000).toISOString();
    render(
      <div>
        <FreshnessChip notAvailable />
        <FreshnessChip lastSeenIso={null} />
        <FreshnessChip lastSeenIso={oldIso} staleAfterMs={2000} />
      </div>,
    );
    expect(screen.getByText("Not available")).toBeInTheDocument();
    expect(screen.getByText("No data")).toBeInTheDocument();
    expect(screen.getByText(/Stale \(last seen/)).toBeInTheDocument();
  });
});

describe("ModeBanner", () => {
  beforeEach(() => {
    useSystemStore.setState({ serverReachable: true, health: null });
  });

  it("displays persistent amber DEMO MODE banner when operating_mode is demo", () => {
    useSystemStore.setState({
      serverReachable: true,
      health: {
        status: "ok",
        environment: "development",
        operating_mode: "demo",
        default_robot_id: "agri-01",
        robot_name: "AgriGuardian",
        robot_reported_mode: null,
        connections: {
          app_to_server: "connected",
          server_to_esp32: "disconnected",
          server_to_pi: "disconnected",
        },
        hardware_profile: {
          gps_enabled: false,
          bms_enabled: false,
          solar_current_enabled: false,
          pump_feedback_enabled: false,
          weeder_current_enabled: false,
          spray_pwm_enabled: false,
        },
        smtp_configured: false,
        phase: 1,
      },
    });
    render(<ModeBanner />);
    expect(screen.getByText(/DEMO MODE/)).toBeInTheDocument();
  });
});

describe("FixedEstop", () => {
  beforeEach(() => {
    useSystemStore.setState({
      serverReachable: true,
      estopState: "IDLE",
      estopMessage: null,
      estopGuidance: null,
      health: {
        status: "ok",
        environment: "development",
        operating_mode: "demo",
        default_robot_id: "agri-01",
        robot_name: "AgriGuardian",
        robot_reported_mode: null,
        connections: {
          app_to_server: "connected",
          server_to_esp32: "disconnected",
          server_to_pi: "disconnected",
        },
        hardware_profile: {
          gps_enabled: false,
          bms_enabled: false,
          solar_current_enabled: false,
          pump_feedback_enabled: false,
          weeder_current_enabled: false,
          spray_pwm_enabled: false,
        },
        smtp_configured: false,
        phase: 1,
      },
    });
  });

  it("renders read-only E-STOP indicator for viewers", () => {
    useAuthStore.setState({
      user: {
        id: "v1",
        email: "viewer@example.com",
        full_name: "Viewer User",
        role: "viewer",
        is_active: true,
        created_at: new Date().toISOString(),
      },
      accessToken: "tok",
      initialized: true,
    });
    render(
      <MemoryRouter>
        <FixedEstop />
      </MemoryRouter>,
    );
    expect(screen.getByTestId("fixed-estop-readonly")).toBeInTheDocument();
    expect(screen.queryByTestId("fixed-estop-button")).not.toBeInTheDocument();
  });

  it("shows honest NOT SENT OFFLINE message when backend returns 503", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            state: "NOT_SENT_OFFLINE",
            confirmed: false,
            message: "Emergency stop command could not be sent: robot link is offline.",
            guidance: "Press the physical stop button on the robot.",
          }),
          { status: 503, headers: { "Content-Type": "application/json" } },
        ),
      ),
    );

    useAuthStore.setState({
      user: {
        id: "o1",
        email: "op@example.com",
        full_name: "Operator User",
        role: "operator",
        is_active: true,
        created_at: new Date().toISOString(),
      },
      accessToken: "tok",
      initialized: true,
    });

    render(
      <MemoryRouter>
        <FixedEstop />
      </MemoryRouter>,
    );
    await userEvent.click(screen.getByTestId("fixed-estop-button"));
    expect(await screen.findByText(/E-STOP NOT SENT \(OFFLINE\)/)).toBeInTheDocument();
    expect(screen.getByText(/Press the physical stop button on the robot\./)).toBeInTheDocument();
    vi.unstubAllGlobals();
  });
});
