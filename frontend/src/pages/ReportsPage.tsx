import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Download, FileBarChart2 } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest, getApiBaseUrl } from "@/api/client";
import { SourceBadge } from "@/components/status/SourceBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuthStore } from "@/stores/authStore";
import { useSystemStore } from "@/stores/systemStore";

interface DailyRow {
  date: string;
  source: "simulated" | "hardware";
  working_hours: number;
  weeds_detected: number;
  weeding_actions: number;
  weeds_verified_removed: number;
  spray_duration_s: number;
  estimated_spray_volume_ml: number;
  battery_energy_wh_est: number;
  fault_count: number;
}

interface ReportResponse {
  robot_id: string;
  source: "simulated" | "hardware";
  days: number;
  totals: {
    working_hours: number;
    weeds_detected: number;
    weeding_actions: number;
    weeds_verified_removed: number;
    spray_duration_s: number;
    estimated_spray_volume_ml: number;
    battery_energy_wh_est: number;
    fault_count: number;
  };
  daily: DailyRow[];
}

export function ReportsPage() {
  const health = useSystemStore((s) => s.health);
  const accessToken = useAuthStore((s) => s.accessToken);
  const robotId = health?.default_robot_id ?? "agri-01";
  const [days, setDays] = useState(30);

  const reportQuery = useQuery({
    queryKey: ["report-summary", robotId, days, health?.operating_mode],
    queryFn: () =>
      apiRequest<ReportResponse>(`/api/v1/robots/${robotId}/reports/summary?days=${days}`),
  });

  const data = reportQuery.data;
  const source = data?.source ?? (health?.operating_mode === "hardware" ? "hardware" : "simulated");

  async function downloadExport(format: "csv" | "pdf") {
    const res = await fetch(
      `${getApiBaseUrl()}/api/v1/robots/${robotId}/reports/export.${format}?days=${days}`,
      {
        headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
        credentials: "include",
      },
    );
    if (!res.ok) return;
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `agriguardian-${robotId}-${source}-${days}d.${format}`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-primary text-white">
            <FileBarChart2 className="h-5 w-5 text-accent" aria-hidden="true" />
          </span>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-ink">Reports &amp; History</h1>
            <p className="mt-0.5 text-sm text-ink-muted">Single-source exports (never mixes simulated and hardware data).</p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <SourceBadge source={source} />
          <select
            aria-label="Date range"
            value={days}
            onChange={(e) => setDays(Number(e.target.value))}
            className="min-h-12 rounded-lg border border-border-subtle bg-surface px-3 text-sm font-semibold text-ink"
          >
            <option value={7}>Last 7 days</option>
            <option value={14}>Last 14 days</option>
            <option value={30}>Last 30 days</option>
          </select>
          <Button variant="secondary" onClick={() => downloadExport("csv")}>
            <Download className="h-4 w-4" aria-hidden="true" />
            <span>CSV</span>
          </Button>
          <Button variant="default" onClick={() => downloadExport("pdf")}>
            <Download className="h-4 w-4" aria-hidden="true" />
            <span>PDF</span>
          </Button>
        </div>
      </div>

      <section className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-1">
            <CardTitle className="text-xs text-ink-muted">Working hours</CardTitle>
          </CardHeader>
          <CardContent className="tabular-nums text-2xl font-extrabold">{data?.totals.working_hours.toFixed(1) ?? "0.0"} h</CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-1">
            <CardTitle className="text-xs text-ink-muted">Weeds detected</CardTitle>
          </CardHeader>
          <CardContent className="tabular-nums text-2xl font-extrabold">{data?.totals.weeds_detected ?? 0}</CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-1">
            <CardTitle className="text-xs text-ink-muted">Actions / Verified</CardTitle>
          </CardHeader>
          <CardContent className="tabular-nums text-2xl font-extrabold">
            {data ? `${data.totals.weeding_actions} / ${data.totals.weeds_verified_removed}` : "0 / 0"}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-1">
            <CardTitle className="text-xs text-ink-muted">Est. spray volume</CardTitle>
          </CardHeader>
          <CardContent className="tabular-nums text-2xl font-extrabold">
            {data ? `${(data.totals.estimated_spray_volume_ml / 1000).toFixed(1)} L` : "0.0 L"}
          </CardContent>
        </Card>
      </section>

      <Card>
        <CardHeader>
          <CardTitle>Weeding Actions vs Verified Removals</CardTitle>
          <CardDescription>Source: {source} only.</CardDescription>
        </CardHeader>
        <CardContent className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data?.daily ?? []}>
              <CartesianGrid strokeDasharray="3 3" stroke="#CDD8D2" />
              <XAxis dataKey="date" tickFormatter={(d: string) => d.slice(5)} tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Legend />
              <Bar dataKey="weeding_actions" name="Actions Performed" fill="#0F3D2E" />
              <Bar dataKey="weeds_verified_removed" name="Verified Removed" fill="#3FA66B" />
            </BarChart>
          </ResponsiveContainer>
        </CardContent>
      </Card>
    </div>
  );
}
