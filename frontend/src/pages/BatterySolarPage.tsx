import { useQuery } from "@tanstack/react-query";
import { BatteryCharging, Sun } from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest } from "@/api/client";
import { FreshnessChip } from "@/components/status/FreshnessChip";
import { SourceBadge } from "@/components/status/SourceBadge";
import { StateBadge } from "@/components/status/StateBadge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useLiveStore } from "@/stores/liveStore";
import { useSystemStore } from "@/stores/systemStore";

interface TelemetryPoint {
  recorded_at: string;
  battery_pct: number | null;
  solar_w: number | null;
}

export function BatterySolarPage() {
  const health = useSystemStore((s) => s.health);
  const telemetry = useLiveStore((s) => s.telemetry);
  const robotId = health?.default_robot_id ?? "agri-01";
  const source = health?.operating_mode === "hardware" ? "hardware" : "simulated";
  const solarEnabled = Boolean(health?.hardware_profile.solar_current_enabled);

  const historyQuery = useQuery({
    queryKey: ["telemetry-history", robotId, source],
    queryFn: () =>
      apiRequest<TelemetryPoint[]>(`/api/v1/robots/${robotId}/history/telemetry?limit=120`),
  });

  const chartData = (historyQuery.data ?? []).map((p) => ({
    label: new Date(p.recorded_at).toLocaleDateString(undefined, { month: "short", day: "numeric" }),
    battery: p.battery_pct,
    solar: p.solar_w,
  }));

  const pct = telemetry?.battery_pct;
  const levelTone = pct == null ? "offline" : pct <= 15 ? "danger" : pct <= 30 ? "warning" : "ok";
  const levelLabel = pct == null ? "No data" : pct <= 15 ? "Critical (≤15%)" : pct <= 30 ? "Low (≤30%)" : "Healthy";

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-primary text-white">
            <BatteryCharging className="h-5 w-5 text-accent" aria-hidden="true" />
          </span>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-ink">Battery &amp; Solar</h1>
            <p className="mt-0.5 text-sm text-ink-muted">Low warning: 30% · Critical cutoff (stops tools &amp; blocks AUTO): 15%.</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <SourceBadge source={source} />
          <StateBadge tone={levelTone} label={levelLabel} />
        </div>
      </div>

      <section className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-1">
            <CardTitle className="text-xs text-ink-muted">Charge (Estimated)</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="tabular-nums text-3xl font-extrabold text-ink">{pct != null ? `${pct.toFixed(0)}%` : "No data"}</p>
            <FreshnessChip
              lastSeenIso={telemetry?.timestamp_utc}
              estimatedMethod="voltage curve"
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-1">
            <CardTitle className="text-xs text-ink-muted">Pack Voltage</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="tabular-nums text-3xl font-extrabold text-ink">
              {telemetry?.battery_v != null ? `${telemetry.battery_v.toFixed(1)} V` : "No data"}
            </p>
            <p className="text-xs text-ink-muted">
              {telemetry?.battery_charging ? "Solar charging active" : "Discharging"}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-1">
            <CardTitle className="flex items-center gap-1.5 text-xs text-ink-muted">
              <Sun className="h-4 w-4 text-primary" aria-hidden="true" />
              <span>Solar Power</span>
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="tabular-nums text-3xl font-extrabold text-ink">
              {!solarEnabled ? "Not available" : telemetry?.solar_w != null ? `${telemetry.solar_w.toFixed(0)} W` : "No data"}
            </p>
            <FreshnessChip lastSeenIso={telemetry?.timestamp_utc} notAvailable={!solarEnabled} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-1">
            <CardTitle className="text-xs text-ink-muted">Est. Remaining Runtime</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="tabular-nums text-3xl font-extrabold text-ink">
              {telemetry?.est_runtime_min != null ? `${telemetry.est_runtime_min} min` : "No data"}
            </p>
            <p className="text-xs text-ink-muted">Battery health: Not available (no BMS)</p>
          </CardContent>
        </Card>
      </section>

      <Card>
        <CardHeader>
          <CardTitle>30-Day Battery % &amp; Solar Output Trend</CardTitle>
          <CardDescription>Source: {source} only ({chartData.length} logged points).</CardDescription>
        </CardHeader>
        <CardContent className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#CDD8D2" />
              <XAxis dataKey="label" tick={{ fontSize: 11 }} minTickGap={24} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Area type="monotone" dataKey="battery" name="Battery %" stroke="#0F3D2E" fill="#3FA66B" fillOpacity={0.25} />
              {solarEnabled && (
                <Area type="monotone" dataKey="solar" name="Solar W" stroke="#B45309" fill="#FEF3C7" fillOpacity={0.45} />
              )}
            </AreaChart>
          </ResponsiveContainer>
        </CardContent>
      </Card>
    </div>
  );
}
