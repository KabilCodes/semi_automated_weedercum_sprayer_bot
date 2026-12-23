import { useState } from "react";
import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";
import { CommandStatusPill } from "@/components/controls/CommandStatusPill";
import { ConfirmSafetyDialog } from "@/components/controls/ConfirmSafetyDialog";
import { SourceBadge } from "@/components/status/SourceBadge";
import { StateBadge } from "@/components/status/StateBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useRobotCommand } from "@/hooks/useRobotCommand";
import { useAuthStore } from "@/stores/authStore";
import { useLiveStore } from "@/stores/liveStore";
import { useSystemStore } from "@/stores/systemStore";

const PRESETS = [300, 350, 375, 400, 450];

export function ClearancePage() {
  const user = useAuthStore((s) => s.user);
  const health = useSystemStore((s) => s.health);
  const telemetry = useLiveStore((s) => s.telemetry);
  const { sendCommand } = useRobotCommand();
  const [targetMm, setTargetMm] = useState(375);
  const [pendingTarget, setPendingTarget] = useState<number | null>(null);

  const canControl = user?.role === "admin" || user?.role === "operator";
  const current = telemetry?.clearance_mm ?? 375;
  const actuators = telemetry?.actuators_mm ?? { fl: 375, fr: 375, rl: 375, rr: 375 };
  const faults = telemetry?.actuator_faults ?? { fl: null, fr: null, rl: null, rr: null };

  function requestClearance(nextMm: number) {
    const clamped = Math.max(300, Math.min(450, nextMm));
    setTargetMm(clamped);
    if (Math.abs(clamped - current) > 30) {
      setPendingTarget(clamped);
    } else {
      sendCommand("CLEARANCE_SET", { target_mm: clamped, confirmed: false });
    }
  }

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-primary text-white">
            <ArrowUpDown className="h-5 w-5 text-accent" aria-hidden="true" />
          </span>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-ink">Ground Clearance</h1>
            <p className="mt-0.5 text-sm text-ink-muted">Enforced range 300–450 mm · stationary with weeder OFF only.</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <SourceBadge source={health?.operating_mode === "hardware" ? "hardware" : "simulated"} />
          <StateBadge
            tone={telemetry?.clearance_moving ? "warning" : "ok"}
            label={telemetry?.clearance_moving ? "Adjusting" : `${current.toFixed(0)} mm`}
          />
        </div>
      </div>

      <CommandStatusPill />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Target Height Control</CardTitle>
            <CardDescription>Changes larger than 30 mm require confirmation.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <div className="flex items-baseline justify-between">
              <span className="text-sm font-semibold text-ink-muted">Current height</span>
              <span className="tabular-nums text-3xl font-extrabold text-primary">{current.toFixed(0)} mm</span>
            </div>

            <label className="flex flex-col gap-1.5 text-xs font-semibold text-ink">
              <span>Target: {targetMm} mm (300–450 mm)</span>
              <input
                type="range"
                min={300}
                max={450}
                step={5}
                value={targetMm}
                disabled={!canControl}
                onChange={(e) => setTargetMm(Number(e.target.value))}
                className="h-10 accent-primary"
              />
            </label>

            <div className="flex flex-wrap gap-2">
              {PRESETS.map((p) => (
                <Button
                  key={p}
                  size="sm"
                  variant="secondary"
                  disabled={!canControl}
                  onClick={() => requestClearance(p)}
                >
                  {p} mm
                </Button>
              ))}
            </div>

            <div className="grid grid-cols-3 gap-2">
              <Button variant="secondary" disabled={!canControl} onClick={() => requestClearance(current - 15)}>
                <ArrowDown className="h-4 w-4" aria-hidden="true" />
                <span>-15 mm</span>
              </Button>
              <Button disabled={!canControl} onClick={() => requestClearance(targetMm)}>
                Apply
              </Button>
              <Button variant="secondary" disabled={!canControl} onClick={() => requestClearance(current + 15)}>
                <ArrowUp className="h-4 w-4" aria-hidden="true" />
                <span>+15 mm</span>
              </Button>
            </div>

            <Button
              variant={telemetry?.clearance_auto_terrain ? "accent" : "secondary"}
              disabled={!canControl}
              onClick={() =>
                sendCommand("CLEARANCE_AUTO_SET", { enabled: !telemetry?.clearance_auto_terrain })
              }
            >
              Auto terrain mode: {telemetry?.clearance_auto_terrain ? "ON" : "OFF"}
            </Button>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Four Motorised Height Actuators</CardTitle>
            <CardDescription>Synchronized small steps with limit and mismatch monitoring.</CardDescription>
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-3">
            {(["fl", "fr", "rl", "rr"] as const).map((corner) => {
              const val = actuators[corner];
              const pct = Math.max(0, Math.min(100, ((val - 300) / 150) * 100));
              const fault = faults[corner];
              return (
                <div
                  key={corner}
                  className={`rounded-xl border p-3 ${fault ? "border-danger-border bg-danger-bg" : "border-border-subtle bg-surface-muted/40"}`}
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold uppercase text-ink">{corner}</span>
                    <StateBadge tone={fault ? "danger" : "ok"} label={fault ? "FAULT" : "OK"} />
                  </div>
                  <p className="mt-1 tabular-nums text-xl font-bold text-ink">{val.toFixed(0)} mm</p>
                  <div className="mt-2 h-2.5 w-full overflow-hidden rounded-full bg-white border border-border-subtle">
                    <div
                      className={`h-full ${fault ? "bg-danger" : "bg-accent-dark"}`}
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                  {fault && <p className="mt-1 text-[11px] font-bold text-danger-dark">{fault}</p>}
                </div>
              );
            })}
          </CardContent>
        </Card>
      </div>

      <ConfirmSafetyDialog
        open={pendingTarget !== null}
        onOpenChange={(open) => !open && setPendingTarget(null)}
        title={`Confirm Large Clearance Change (${pendingTarget ?? 0} mm)`}
        description={`Moving from ${current.toFixed(0)} mm to ${pendingTarget ?? 0} mm exceeds 30 mm. Ensure robot is stationary, level, and the weeder is OFF.`}
        confirmLabel="Move Actuators"
        onConfirm={() => {
          if (pendingTarget !== null) {
            sendCommand("CLEARANCE_SET", { target_mm: pendingTarget, confirmed: true });
          }
        }}
      />
    </div>
  );
}
