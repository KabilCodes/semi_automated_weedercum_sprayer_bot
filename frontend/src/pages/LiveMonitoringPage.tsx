import { useCallback, useEffect, useRef, useState } from "react";
import {
  ArrowDown,
  ArrowLeft,
  ArrowRight,
  ArrowUp,
  Lock,
  MapPinOff,
  Square,
  Unlock,
} from "lucide-react";
import { apiRequest, ApiError } from "@/api/client";
import { CommandStatusPill } from "@/components/controls/CommandStatusPill";
import { SimulatedCameraFeed } from "@/components/controls/SimulatedCameraFeed";
import { SourceBadge } from "@/components/status/SourceBadge";
import { StateBadge } from "@/components/status/StateBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useRobotCommand } from "@/hooks/useRobotCommand";
import { useAuthStore } from "@/stores/authStore";
import { useLiveStore } from "@/stores/liveStore";
import { useSystemStore } from "@/stores/systemStore";

export function LiveMonitoringPage() {
  const user = useAuthStore((s) => s.user);
  const health = useSystemStore((s) => s.health);
  const telemetry = useLiveStore((s) => s.telemetry);
  const controlLock = useLiveStore((s) => s.controlLock);
  const connections = useLiveStore((s) => s.connections);
  const setFeedback = useLiveStore((s) => s.setFeedback);
  const { sendCommand, robotId } = useRobotCommand();

  const [speedScale, setSpeedScale] = useState(0.5);
  const activeDriveRef = useRef<{ linear: number; angular: number } | null>(null);
  const canControl = user?.role === "admin" || user?.role === "operator";
  const espOnline = connections.server_to_esp32 === "connected";
  const lockOwnedByOther = Boolean(controlLock && controlLock.user_id !== user?.id);
  const controlsDisabled = !canControl || !espOnline || lockOwnedByOther || Boolean(telemetry?.estop_latched);

  const stopMotion = useCallback(() => {
    if (activeDriveRef.current !== null) {
      activeDriveRef.current = null;
      sendCommand("DRIVE_SET", { linear: 0, angular: 0 }, 1500);
    }
  }, [sendCommand]);

  const startDrive = useCallback(
    (linear: number, angular: number) => {
      if (controlsDisabled) return;
      activeDriveRef.current = { linear: linear * speedScale, angular: angular * speedScale };
      sendCommand("DRIVE_SET", activeDriveRef.current, 1500);
    },
    [controlsDisabled, sendCommand, speedScale],
  );

  // Heartbeat loop while moving + stop immediately on blur / tab hidden
  useEffect(() => {
    const hb = window.setInterval(() => {
      if (activeDriveRef.current !== null) {
        sendCommand("HEARTBEAT", {}, 1500);
      }
    }, 200);

    const handleStop = () => stopMotion();
    const handleVisibility = () => {
      if (document.hidden) stopMotion();
    };
    window.addEventListener("blur", handleStop);
    document.addEventListener("visibilitychange", handleVisibility);
    return () => {
      window.clearInterval(hb);
      window.removeEventListener("blur", handleStop);
      document.removeEventListener("visibilitychange", handleVisibility);
      stopMotion();
    };
  }, [sendCommand, stopMotion]);

  // Keyboard support: WASD / Arrow keys, Space = Stop
  useEffect(() => {
    const down = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      if (e.repeat) return;
      if (e.code === "Space") {
        e.preventDefault();
        sendCommand("STOP_MOTION", {}, 1500);
        activeDriveRef.current = null;
      } else if (e.key === "w" || e.key === "ArrowUp") startDrive(1, 0);
      else if (e.key === "s" || e.key === "ArrowDown") startDrive(-1, 0);
      else if (e.key === "a" || e.key === "ArrowLeft") startDrive(0, -1);
      else if (e.key === "d" || e.key === "ArrowRight") startDrive(0, 1);
    };
    const up = (e: KeyboardEvent) => {
      if (["w", "a", "s", "d", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(e.key)) {
        stopMotion();
      }
    };
    window.addEventListener("keydown", down);
    window.addEventListener("keyup", up);
    return () => {
      window.removeEventListener("keydown", down);
      window.removeEventListener("keyup", up);
    };
  }, [sendCommand, startDrive, stopMotion]);

  async function toggleLock() {
    try {
      if (controlLock && controlLock.user_id === user?.id) {
        await apiRequest(`/api/v1/robots/${robotId}/lock`, { method: "DELETE" });
        setFeedback({ type: "LOCK", lifecycle: "COMPLETED", message: "Control lock released.", timestamp: Date.now() });
      } else {
        await apiRequest(`/api/v1/robots/${robotId}/lock`, { method: "POST" });
        setFeedback({ type: "LOCK", lifecycle: "COMPLETED", message: "Control lock acquired.", timestamp: Date.now() });
      }
    } catch (err) {
      setFeedback({
        type: "LOCK",
        lifecycle: "REJECTED",
        message: err instanceof ApiError ? err.detail : "Could not change control lock.",
        timestamp: Date.now(),
      });
    }
  }

  const obs = telemetry?.obstacles_cm ?? { front: null, rear: null, left: null, right: null };

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-ink">Live Monitoring</h1>
          <p className="mt-0.5 text-sm text-ink-muted">
            Hold-to-move drive (WASD / Arrows, Space = Stop). Releasing or leaving tab halts immediately.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <SourceBadge source={health?.operating_mode === "hardware" ? "hardware" : "simulated"} />
          <StateBadge tone={espOnline ? "ok" : "offline"} label={telemetry?.robot_mode ?? "OFFLINE"} />
        </div>
      </div>

      <CommandStatusPill />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="flex flex-col gap-4 lg:col-span-2">
          <Card>
            <CardHeader className="flex-row items-center justify-between pb-2">
              <div>
                <CardTitle>Front Camera Feed</CardTitle>
                <CardDescription>Watermarked SIMULATED in Demo Mode.</CardDescription>
              </div>
              <span className="tabular-nums text-xs font-semibold text-ink-muted">
                Speed: {telemetry ? `${telemetry.speed_mps.toFixed(2)} m/s` : "No data"}
              </span>
            </CardHeader>
            <CardContent>
              <SimulatedCameraFeed />
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex-row items-center gap-2 pb-2">
              <MapPinOff className="h-5 w-5 text-ink-muted" aria-hidden="true" />
              <div>
                <CardTitle>GPS Map</CardTitle>
                <CardDescription>
                  {health?.hardware_profile.gps_enabled
                    ? "Waiting for GPS fix."
                    : "Not available — GPS module not fitted in current hardware profile."}
                </CardDescription>
              </div>
            </CardHeader>
          </Card>
        </div>

        <div className="flex flex-col gap-4">
          <Card>
            <CardHeader className="pb-2">
              <CardTitle>Control Lock</CardTitle>
              <CardDescription>
                {controlLock
                  ? controlLock.user_id === user?.id
                    ? "You hold the control lock."
                    : `Watch-only — controlled by ${controlLock.full_name}.`
                  : "Unlocked — acquire to drive."}
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Button
                variant={controlLock?.user_id === user?.id ? "secondary" : "default"}
                disabled={!canControl || lockOwnedByOther}
                onClick={toggleLock}
                className="w-full"
              >
                {controlLock?.user_id === user?.id ? (
                  <>
                    <Unlock className="h-4 w-4" aria-hidden="true" />
                    <span>Release lock</span>
                  </>
                ) : (
                  <>
                    <Lock className="h-4 w-4" aria-hidden="true" />
                    <span>{canControl ? "Acquire lock" : "Read-only role"}</span>
                  </>
                )}
              </Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle>Drive Control (Hold-to-Move)</CardTitle>
              <CardDescription>Max speed limit: {(speedScale * 100).toFixed(0)}% ({speedScale.toFixed(2)} m/s)</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-4">
              <label className="flex flex-col gap-1 text-xs font-semibold text-ink">
                <span>Speed slider</span>
                <input
                  type="range"
                  min={0.2}
                  max={1.0}
                  step={0.1}
                  value={speedScale}
                  onChange={(e) => setSpeedScale(Number(e.target.value))}
                  className="h-10 accent-primary cursor-pointer"
                />
              </label>

              <div className="grid grid-cols-3 gap-2">
                <div />
                <Button
                  disabled={controlsDisabled}
                  onPointerDown={() => startDrive(1, 0)}
                  onPointerUp={stopMotion}
                  onPointerLeave={stopMotion}
                  onPointerCancel={stopMotion}
                  aria-label="Hold to move forward"
                >
                  <ArrowUp className="h-5 w-5" />
                </Button>
                <div />
                <Button
                  disabled={controlsDisabled}
                  onPointerDown={() => startDrive(0, -1)}
                  onPointerUp={stopMotion}
                  onPointerLeave={stopMotion}
                  onPointerCancel={stopMotion}
                  aria-label="Hold to turn left"
                >
                  <ArrowLeft className="h-5 w-5" />
                </Button>
                <Button
                  variant="danger"
                  disabled={!canControl}
                  onClick={() => {
                    activeDriveRef.current = null;
                    sendCommand("STOP_MOTION", {}, 1500);
                  }}
                  aria-label="Stop motion"
                >
                  <Square className="h-5 w-5" />
                </Button>
                <Button
                  disabled={controlsDisabled}
                  onPointerDown={() => startDrive(0, 1)}
                  onPointerUp={stopMotion}
                  onPointerLeave={stopMotion}
                  onPointerCancel={stopMotion}
                  aria-label="Hold to turn right"
                >
                  <ArrowRight className="h-5 w-5" />
                </Button>
                <div />
                <Button
                  disabled={controlsDisabled}
                  onPointerDown={() => startDrive(-1, 0)}
                  onPointerUp={stopMotion}
                  onPointerLeave={stopMotion}
                  onPointerCancel={stopMotion}
                  aria-label="Hold to move backward"
                >
                  <ArrowDown className="h-5 w-5" />
                </Button>
                <div />
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle>Obstacle Sensors</CardTitle>
              <CardDescription>Auto-stops within 60 cm.</CardDescription>
            </CardHeader>
            <CardContent className="grid grid-cols-2 gap-2 text-xs">
              {(["front", "rear", "left", "right"] as const).map((dir) => {
                const dist = obs[dir];
                const warn = dist != null && dist <= 60;
                return (
                  <div
                    key={dir}
                    className={`rounded-lg border p-2.5 ${warn ? "border-danger-border bg-danger-bg text-danger-dark" : "border-border-subtle bg-surface-muted/50"}`}
                  >
                    <p className="font-semibold uppercase">{dir}</p>
                    <p className="tabular-nums text-base font-bold">
                      {dist != null ? `${dist.toFixed(0)} cm` : "No data"}
                    </p>
                  </div>
                );
              })}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
