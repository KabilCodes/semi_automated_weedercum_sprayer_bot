import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  ArrowUpDown,
  Battery,
  Droplets,
  Gauge,
  ScanSearch,
  Scissors,
  ShieldAlert,
  Sun,
  WifiOff,
} from "lucide-react";
import { Link } from "react-router-dom";
import { apiRequest } from "@/api/client";
import { FreshnessChip } from "@/components/status/FreshnessChip";
import { LinkTriad } from "@/components/status/LinkTriad";
import { SourceBadge } from "@/components/status/SourceBadge";
import { StateBadge } from "@/components/status/StateBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { formatLocalTime } from "@/lib/utils";
import { useAuthStore } from "@/stores/authStore";
import { useLiveStore } from "@/stores/liveStore";
import { useSystemStore } from "@/stores/systemStore";

export function DashboardPage() {
  const user = useAuthStore((s) => s.user);
  const health = useSystemStore((s) => s.health);
  const serverReachable = useSystemStore((s) => s.serverReachable);
  const telemetry = useLiveStore((s) => s.telemetry);
  const connections = useLiveStore((s) => s.connections);

  const robotId = health?.default_robot_id ?? "agri-01";
  const source = health?.operating_mode === "hardware" ? "hardware" : "simulated";
  const hw = health?.hardware_profile;
  const espConnected = connections.server_to_esp32 === "connected";

  const alertsQuery = useQuery({
    queryKey: ["alerts", robotId, source],
    queryFn: () =>
      apiRequest<Array<{ id: string; severity: string; code: string; message: string; raised_at: string; resolved_at: string | null }>>(
        `/api/v1/robots/${robotId}/history/alerts?limit=6`,
      ),
  });

  const reportQuery = useQuery({
    queryKey: ["report-today", robotId, source],
    queryFn: () =>
      apiRequest<{
        daily: Array<{
          date: string;
          weeds_detected: number;
          weeding_actions: number;
          weeds_verified_removed: number;
          estimated_spray_volume_ml: number;
        }>;
      }>(`/api/v1/robots/${robotId}/reports/summary?days=1`),
  });

  const today = reportQuery.data?.daily?.[0];

  const kpiCards = [
    {
      title: "Robot Mode",
      value: espConnected && telemetry ? telemetry.robot_mode : "No data",
      icon: Activity,
      detail: <FreshnessChip lastSeenIso={espConnected ? telemetry?.timestamp_utc : null} />,
    },
    {
      title: "Battery",
      value: espConnected && telemetry?.battery_pct != null ? `${telemetry.battery_pct.toFixed(0)}%` : "No data",
      icon: Battery,
      detail:
        espConnected && telemetry ? (
          <FreshnessChip
            lastSeenIso={telemetry.timestamp_utc}
            estimatedMethod={telemetry.battery_pct_is_estimated ? "voltage curve" : undefined}
          />
        ) : (
          <FreshnessChip lastSeenIso={null} />
        ),
    },
    {
      title: "Solar Charging",
      value: !hw?.solar_current_enabled
        ? "Not available"
        : espConnected && telemetry?.solar_w != null
          ? `${telemetry.solar_w.toFixed(0)} W`
          : "No data",
      icon: Sun,
      detail: hw?.solar_current_enabled && espConnected && telemetry ? (
        <StateBadge
          tone={telemetry.battery_charging ? "ok" : "neutral"}
          label={telemetry.battery_charging ? "Charging" : "Discharging"}
        />
      ) : (
        <FreshnessChip lastSeenIso={null} notAvailable={!hw?.solar_current_enabled} />
      ),
    },
    {
      title: "Tank Level",
      value:
        espConnected && telemetry?.tank_liters != null
          ? `${telemetry.tank_liters.toFixed(1)} / ${telemetry.tank_capacity_liters} L`
          : "No data",
      icon: Droplets,
      detail:
        espConnected && telemetry?.tank_pct != null ? (
          <span className="text-xs text-ink-muted tabular-nums">{telemetry.tank_pct.toFixed(0)}% full</span>
        ) : (
          <FreshnessChip lastSeenIso={null} />
        ),
    },
    {
      title: "Speed",
      value: espConnected && telemetry ? `${telemetry.speed_mps.toFixed(2)} m/s` : "No data",
      icon: Gauge,
      detail: <FreshnessChip lastSeenIso={espConnected ? telemetry?.timestamp_utc : null} />,
    },
    {
      title: "Ground Clearance",
      value: espConnected && telemetry ? `${telemetry.clearance_mm.toFixed(0)} mm` : "No data",
      icon: ArrowUpDown,
      detail: <span className="text-xs text-ink-muted">Allowed range: 300–450 mm</span>,
    },
  ];

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-ink">Dashboard</h1>
          <p className="mt-0.5 text-sm text-ink-muted">
            Signed in as <span className="font-semibold text-ink">{user?.full_name}</span> ({user?.role}).
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <SourceBadge source={source} />
          <StateBadge
            tone={serverReachable ? "ok" : "danger"}
            label={serverReachable ? "API Online" : "API Offline"}
          />
        </div>
      </div>

      {!espConnected && (
        <div
          role="alert"
          className="flex flex-wrap items-center gap-2.5 rounded-xl border border-warning-border bg-warning-bg px-4 py-3 text-sm text-warning"
        >
          <WifiOff className="h-5 w-5 shrink-0" aria-hidden="true" />
          <div>
            <p className="font-bold">ESP32 link disconnected — motion and spray controls disabled</p>
            <p className="text-xs sm:text-sm">Reconnect the link (or clear Connection Loss in Demo Faults) to resume monitoring.</p>
          </div>
        </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Connection Health</CardTitle>
          <CardDescription>App–server, server–ESP32, and server–Pi AI shown separately.</CardDescription>
        </CardHeader>
        <CardContent>
          <LinkTriad
            appToServer={serverReachable ? "connected" : "disconnected"}
            serverToEsp32={connections.server_to_esp32}
            serverToPi={connections.server_to_pi}
          />
        </CardContent>
      </Card>

      <section aria-label="Live telemetry overview" className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {kpiCards.map((card) => {
          const Icon = card.icon;
          return (
            <Card key={card.title}>
              <CardHeader className="flex-row items-center justify-between pb-2">
                <CardTitle className="text-sm font-semibold text-ink-muted">{card.title}</CardTitle>
                <Icon className="h-5 w-5 text-primary" aria-hidden="true" />
              </CardHeader>
              <CardContent className="flex flex-col gap-1.5">
                <p className="tabular-nums text-2xl font-bold text-ink">{card.value}</p>
                {card.detail}
              </CardContent>
            </Card>
          );
        })}
      </section>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Today&apos;s Operations Summary</CardTitle>
            <CardDescription>Source filter: {source} only (never mixed).</CardDescription>
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-3 text-sm">
            <div className="rounded-lg border border-border-subtle bg-surface-muted/50 p-3">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-ink-muted">
                <ScanSearch className="h-4 w-4" aria-hidden="true" />
                <span>Weeds detected</span>
              </div>
              <p className="mt-1 tabular-nums text-lg font-bold text-ink">{today ? today.weeds_detected : "No data"}</p>
            </div>
            <div className="rounded-lg border border-border-subtle bg-surface-muted/50 p-3">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-ink-muted">
                <Scissors className="h-4 w-4" aria-hidden="true" />
                <span>Weeding actions</span>
              </div>
              <p className="mt-1 tabular-nums text-lg font-bold text-ink">{today ? today.weeding_actions : "No data"}</p>
            </div>
            <div className="rounded-lg border border-border-subtle bg-surface-muted/50 p-3">
              <div className="text-xs font-semibold text-ink-muted">Weeds verified removed</div>
              <p className="mt-1 tabular-nums text-lg font-bold text-ink">{today ? today.weeds_verified_removed : "No data"}</p>
              <p className="text-[11px] text-ink-muted">Requires follow-up camera check</p>
            </div>
            <div className="rounded-lg border border-border-subtle bg-surface-muted/50 p-3">
              <div className="text-xs font-semibold text-ink-muted">Est. spray volume</div>
              <p className="mt-1 tabular-nums text-lg font-bold text-ink">
                {today ? `${(today.estimated_spray_volume_ml / 1000).toFixed(2)} L` : "No data"}
              </p>
              <p className="text-[11px] text-ink-muted">Estimated (duration × flow rate)</p>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Recent Alerts</CardTitle>
            <CardDescription>Source: {source} · newest first.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-2.5">
            {alertsQuery.data && alertsQuery.data.length > 0 ? (
              alertsQuery.data.slice(0, 4).map((a) => (
                <div key={a.id} className="flex items-start justify-between gap-2 rounded-lg border border-border-subtle px-3 py-2 text-xs">
                  <div className="min-w-0">
                    <div className="flex items-center gap-1.5">
                      <StateBadge
                        tone={a.severity === "critical" ? "danger" : a.severity === "warning" ? "warning" : "neutral"}
                        label={a.code}
                      />
                    </div>
                    <p className="mt-1 text-ink">{a.message}</p>
                  </div>
                  <span className="shrink-0 tabular-nums text-[11px] text-ink-muted">
                    {formatLocalTime(a.raised_at)}
                  </span>
                </div>
              ))
            ) : (
              <div className="flex items-center gap-2 rounded-lg border border-border-subtle bg-surface-muted/50 p-3.5 text-sm text-ink-muted">
                <ShieldAlert className="h-5 w-5 shrink-0 text-primary" aria-hidden="true" />
                <span>No alerts recorded yet.</span>
              </div>
            )}
            <div className="flex flex-wrap gap-2 pt-1">
              <Button asChild variant="secondary">
                <Link to="/live">Live Monitoring</Link>
              </Button>
              <Button asChild variant="secondary">
                <Link to="/reports">Full Reports</Link>
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
