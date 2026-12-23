import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Scissors } from "lucide-react";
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

interface WeedingRow {
  id: string;
  control_mode: string;
  started_at: string;
  action_count: number;
  verified_removed_count: number;
  avg_current_a: number | null;
  stop_reason: string | null;
}

export function WeederControlPage() {
  const user = useAuthStore((s) => s.user);
  const health = useSystemStore((s) => s.health);
  const telemetry = useLiveStore((s) => s.telemetry);
  const { sendCommand, robotId } = useRobotCommand();
  const [confirmMode, setConfirmMode] = useState<"manual" | "auto" | null>(null);

  const canControl = user?.role === "admin" || user?.role === "operator";
  const source = health?.operating_mode === "hardware" ? "hardware" : "simulated";
  const hasCurrent = Boolean(health?.hardware_profile.weeder_current_enabled);
  const isOn = Boolean(telemetry?.weeder_commanded);

  const historyQuery = useQuery({
    queryKey: ["weeding-history", robotId, source],
    queryFn: () => apiRequest<WeedingRow[]>(`/api/v1/robots/${robotId}/history/weeding?limit=20`),
  });

  const totalActions = (historyQuery.data ?? []).reduce((acc, r) => acc + r.action_count, 0);
  const totalVerified = (historyQuery.data ?? []).reduce((acc, r) => acc + r.verified_removed_count, 0);

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-primary text-white">
            <Scissors className="h-5 w-5 text-accent" aria-hidden="true" />
          </span>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-ink">Weeder Control</h1>
            <p className="mt-0.5 text-sm text-ink-muted">Mechanical weeder motor state, separate action vs verified-removal tracking.</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <SourceBadge source={source} />
          <StateBadge tone={isOn ? "warning" : "neutral"} label={isOn ? "Weeder ON" : "Weeder OFF"} />
        </div>
      </div>

      <CommandStatusPill />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Motor &amp; Metrics</CardTitle>
            <CardDescription>Verified removal requires a follow-up camera check.</CardDescription>
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-3 text-sm">
            <div className="rounded-lg border border-border-subtle bg-surface-muted/50 p-3">
              <p className="text-xs font-semibold text-ink-muted">Motor current</p>
              <p className="mt-1 tabular-nums text-lg font-bold text-ink">
                {!hasCurrent ? "Not available" : telemetry?.weeder_current_a != null ? `${telemetry.weeder_current_a.toFixed(1)} A` : "No data"}
              </p>
            </div>
            <div className="rounded-lg border border-border-subtle bg-surface-muted/50 p-3">
              <p className="text-xs font-semibold text-ink-muted">Mode</p>
              <p className="mt-1 font-bold uppercase text-ink">{telemetry?.weeder_mode ?? "No data"}</p>
            </div>
            <div className="rounded-lg border border-border-subtle bg-surface-muted/50 p-3">
              <p className="text-xs font-semibold text-ink-muted">Weeding actions performed</p>
              <p className="mt-1 tabular-nums text-xl font-bold text-ink">{totalActions}</p>
            </div>
            <div className="rounded-lg border border-border-subtle bg-surface-muted/50 p-3">
              <p className="text-xs font-semibold text-ink-muted">Weeds verified removed</p>
              <p className="mt-1 tabular-nums text-xl font-bold text-ok">{totalVerified}</p>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Controls &amp; Safety Warnings</CardTitle>
            <CardDescription>Blocked during clearance adjustment, person detection, tilt, or low battery.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-3">
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              <Button
                variant={isOn ? "secondary" : "warning"}
                disabled={!canControl}
                onClick={() =>
                  isOn
                    ? sendCommand("WEEDER_SET", { mode: "manual", enabled: false })
                    : setConfirmMode("manual")
                }
              >
                {isOn ? "Stop Weeder" : "Start Manual Weeder"}
              </Button>
              <Button
                variant="accent"
                disabled={!canControl}
                onClick={() => setConfirmMode("auto")}
              >
                Enable AUTO Weeder
              </Button>
            </div>
            <p className="rounded-lg border border-danger-border bg-danger-bg px-3 py-2 text-xs font-semibold text-danger-dark">
              Hardware warning: Never test real blades with hands near the deck. Always bench-test with blade removed.
            </p>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader className="pb-2">
          <CardTitle>Weeding History</CardTitle>
          <CardDescription>Source: {source} only.</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-2">
          {historyQuery.data?.map((row) => (
            <div key={row.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border-subtle px-3 py-2 text-xs">
              <div className="flex flex-wrap items-center gap-2">
                <StateBadge tone="neutral" label={row.control_mode.toUpperCase()} />
                <span className="font-bold">{row.action_count} actions</span>
                <span className="font-semibold text-ok">{row.verified_removed_count} verified</span>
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
        title={confirmMode === "auto" ? "Enable Automatic Weeding?" : "Start Mechanical Weeder?"}
        description="Confirm the mechanical blade guard area is clear of people, pets, and debris before starting the weeder."
        confirmLabel={confirmMode === "auto" ? "Enable AUTO Weeder" : "Start Weeder"}
        tone="danger"
        onConfirm={() => {
          if (!confirmMode) return;
          sendCommand("WEEDER_SET", { mode: confirmMode, enabled: true, confirmed: true });
        }}
      />
    </div>
  );
}
