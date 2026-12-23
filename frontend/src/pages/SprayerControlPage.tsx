import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Droplets, SprayCan } from "lucide-react";
import { apiRequest } from "@/api/client";
import { CommandStatusPill } from "@/components/controls/CommandStatusPill";
import { ConfirmSafetyDialog } from "@/components/controls/ConfirmSafetyDialog";
import { SourceBadge } from "@/components/status/SourceBadge";
import { StateBadge } from "@/components/status/StateBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useRobotCommand } from "@/hooks/useRobotCommand";
import { formatLocalTime } from "@/lib/utils";
import { useAuthStore } from "@/stores/authStore";
import { useLiveStore } from "@/stores/liveStore";
import { useSystemStore } from "@/stores/systemStore";

interface SprayRow {
  id: string;
  control_mode: string;
  started_at: string;
  duration_s: number | null;
  estimated_volume_ml: number | null;
  pump_sensed_confirmed: boolean | null;
  stop_reason: string | null;
}

export function SprayerControlPage() {
  const user = useAuthStore((s) => s.user);
  const health = useSystemStore((s) => s.health);
  const telemetry = useLiveStore((s) => s.telemetry);
  const { sendCommand, robotId } = useRobotCommand();
  const [confirmMode, setConfirmMode] = useState<"manual" | "auto" | null>(null);
  const [pwm, setPwm] = useState(100);

  const canControl = user?.role === "admin" || user?.role === "operator";
  const source = health?.operating_mode === "hardware" ? "hardware" : "simulated";
  const pwmEnabled = Boolean(health?.hardware_profile.spray_pwm_enabled);
  const pumpFeedback = Boolean(health?.hardware_profile.pump_feedback_enabled);
  const isOn = Boolean(telemetry?.pump_commanded);

  const historyQuery = useQuery({
    queryKey: ["spray-history", robotId, source],
    queryFn: () => apiRequest<SprayRow[]>(`/api/v1/robots/${robotId}/history/spray?limit=20`),
  });

  const tankPct = telemetry?.tank_pct ?? 0;

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-primary text-white">
            <SprayCan className="h-5 w-5 text-accent" aria-hidden="true" />
          </span>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-ink">Sprayer Control</h1>
            <p className="mt-0.5 text-sm text-ink-muted">20 L tank, pump commanded vs sensed status, max run limit, and history.</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <SourceBadge source={source} />
          <StateBadge tone={isOn ? "warning" : "neutral"} label={isOn ? "Pump ON" : "Pump OFF"} />
        </div>
      </div>

      <CommandStatusPill />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Droplets className="h-5 w-5 text-primary" aria-hidden="true" />
              <span>Tank &amp; Pump Status</span>
            </CardTitle>
            <CardDescription>Max continuous run limit: 120 seconds.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <div>
              <div className="mb-1 flex justify-between text-sm font-bold">
                <span>Tank level</span>
                <span className="tabular-nums">
                  {telemetry?.tank_liters != null
                    ? `${telemetry.tank_liters.toFixed(1)} / ${telemetry.tank_capacity_liters} L (${tankPct.toFixed(0)}%)`
                    : "No data"}
                </span>
              </div>
              <div className="h-4 w-full overflow-hidden rounded-full bg-surface-muted border border-border-subtle">
                <div
                  className={`h-full transition-all ${tankPct <= 15 ? "bg-danger" : "bg-accent-dark"}`}
                  style={{ width: `${Math.max(0, Math.min(100, tankPct))}%` }}
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3 text-sm">
              <div className="rounded-lg border border-border-subtle bg-surface-muted/50 p-3">
                <p className="text-xs font-semibold text-ink-muted">Commanded</p>
                <p className="mt-1 font-bold text-ink">{isOn ? "ON" : "OFF"} ({telemetry?.spray_mode ?? "manual"})</p>
              </div>
              <div className="rounded-lg border border-border-subtle bg-surface-muted/50 p-3">
                <p className="text-xs font-semibold text-ink-muted">Sensed (flow/pressure)</p>
                <p className="mt-1 font-bold text-ink">
                  {!pumpFeedback ? "Not sensed" : telemetry?.pump_sensed ? "Flow active" : "Idle"}
                </p>
              </div>
            </div>

            <div className="text-xs text-ink-muted tabular-nums">
              Continuous run timer: <strong>{telemetry?.spray_run_elapsed_s.toFixed(0) ?? 0}s</strong> / 120s
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Controls &amp; Interlocks</CardTitle>
            <CardDescription>Confirmations required before enabling manual or AUTO spray.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-3">
            {pwmEnabled && (
              <label className="flex flex-col gap-1 text-xs font-semibold text-ink">
                <span>PWM intensity: {pwm}%</span>
                <input
                  type="range"
                  min={20}
                  max={100}
                  step={5}
                  value={pwm}
                  disabled={!canControl}
                  onChange={(e) => setPwm(Number(e.target.value))}
                  className="h-10 accent-primary"
                />
              </label>
            )}

            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              <Button
                variant={isOn ? "secondary" : "warning"}
                disabled={!canControl}
                onClick={() =>
                  isOn
                    ? sendCommand("SPRAY_SET", { mode: "manual", enabled: false })
                    : setConfirmMode("manual")
                }
              >
                {isOn ? "Stop Sprayer" : "Start Manual Spray"}
              </Button>
              <Button
                variant="accent"
                disabled={!canControl}
                onClick={() => setConfirmMode("auto")}
              >
                Enable AUTO Spray
              </Button>
            </div>

            <p className="text-xs text-ink-muted">
              Blocked on E-Stop, fault, lost link, low/unknown tank (&le;15%), person detected, tilt &gt;18&deg;, or critical battery (&le;15%).
            </p>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader className="pb-2">
          <CardTitle>Spray History</CardTitle>
          <CardDescription>Source: {source} only.</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-2">
          {historyQuery.data?.map((row) => (
            <div key={row.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border-subtle px-3 py-2 text-xs">
              <div className="flex flex-wrap items-center gap-2">
                <StateBadge tone="neutral" label={row.control_mode.toUpperCase()} />
                <span className="tabular-nums font-bold">{row.duration_s?.toFixed(0) ?? 0}s</span>
                <span className="text-ink-muted">
                  Est. {row.estimated_volume_ml ? `${(row.estimated_volume_ml / 1000).toFixed(2)} L` : "No data"}
                </span>
                {row.stop_reason && <span className="text-ink-muted">· {row.stop_reason}</span>}
              </div>
              <span className="tabular-nums text-ink-muted">{formatLocalTime(row.started_at)}</span>
            </div>
          ))}
        </CardContent>
      </Card>

      <ConfirmSafetyDialog
        open={confirmMode !== null}
        onOpenChange={(open) => !open && setConfirmMode(null)}
        title={confirmMode === "auto" ? "Enable Automatic Spraying?" : "Start Manual Spraying?"}
        description="Confirm that no person or animal is in the spray zone and the tank contains the intended test water/solution."
        confirmLabel={confirmMode === "auto" ? "Enable AUTO Spray" : "Start Spray"}
        onConfirm={() => {
          if (!confirmMode) return;
          sendCommand("SPRAY_SET", {
            mode: confirmMode,
            enabled: true,
            confirmed: true,
            ...(pwmEnabled ? { pwm_pct: pwm } : {}),
          });
        }}
      />
    </div>
  );
}
