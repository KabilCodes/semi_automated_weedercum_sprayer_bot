import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ScanSearch } from "lucide-react";
import { apiRequest } from "@/api/client";
import { CommandStatusPill } from "@/components/controls/CommandStatusPill";
import { SimulatedCameraFeed } from "@/components/controls/SimulatedCameraFeed";
import { SourceBadge } from "@/components/status/SourceBadge";
import { StateBadge } from "@/components/status/StateBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useRobotCommand } from "@/hooks/useRobotCommand";
import { formatLocalTime } from "@/lib/utils";
import { useAuthStore } from "@/stores/authStore";
import { useLiveStore } from "@/stores/liveStore";
import { useSystemStore } from "@/stores/systemStore";

interface DetectionRow {
  id: string;
  source: "simulated" | "hardware";
  detected_at: string;
  class_label: string;
  category: string;
  confidence: number;
  in_spray_zone: boolean;
  follow_up_verified_removed: boolean | null;
}

export function WeedDetectionPage() {
  const user = useAuthStore((s) => s.user);
  const health = useSystemStore((s) => s.health);
  const aiStatus = useLiveStore((s) => s.aiStatus);
  const { sendCommand, robotId } = useRobotCommand();
  const [threshold, setThreshold] = useState(0.55);
  const [filterCat, setFilterCat] = useState("");
  const canControl = user?.role === "admin" || user?.role === "operator";
  const source = health?.operating_mode === "hardware" ? "hardware" : "simulated";

  const historyQuery = useQuery({
    queryKey: ["detections", robotId, source, filterCat],
    queryFn: () =>
      apiRequest<DetectionRow[]>(
        `/api/v1/robots/${robotId}/history/detections?limit=25${filterCat ? `&category=${filterCat}` : ""}`,
      ),
  });

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-primary text-white">
            <ScanSearch className="h-5 w-5 text-accent" aria-hidden="true" />
          </span>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-ink">AI Weed Detection</h1>
            <p className="mt-0.5 text-sm text-ink-muted">Live detection overlay, model status, threshold control, and history.</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <SourceBadge source={source} />
          <StateBadge
            tone={aiStatus?.weed_model_loaded ? "ok" : "warning"}
            label={aiStatus?.weed_model_loaded ? "Weed model active" : "No weed model loaded"}
          />
        </div>
      </div>

      <CommandStatusPill />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader className="pb-2">
            <CardTitle>Live AI View</CardTitle>
            <CardDescription>Boxes update live in Demo Mode (SIMULATED watermark).</CardDescription>
          </CardHeader>
          <CardContent>
            <SimulatedCameraFeed />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle>AI Module Status</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-3 text-sm">
            <div className="flex justify-between gap-2">
              <span className="text-ink-muted">Model</span>
              <span className="font-mono font-semibold text-ink">{aiStatus?.model_name ?? "No weed model loaded"}</span>
            </div>
            <div className="flex justify-between gap-2">
              <span className="text-ink-muted">Version</span>
              <span className="font-mono text-ink">{aiStatus?.model_version ?? "—"}</span>
            </div>
            <div className="flex justify-between gap-2">
              <span className="text-ink-muted">Frame rate</span>
              <span className="tabular-nums font-bold text-ink">{aiStatus ? `${aiStatus.fps.toFixed(1)} FPS` : "No data"}</span>
            </div>
            <div className="flex justify-between gap-2">
              <span className="text-ink-muted">CPU temp</span>
              <span className="text-ink-muted">{aiStatus?.cpu_temp_c != null ? `${aiStatus.cpu_temp_c}°C` : "Not available"}</span>
            </div>
            <div className="border-t border-border-subtle pt-3">
              <label className="flex flex-col gap-1.5 text-xs font-semibold text-ink">
                <span>Confidence threshold: {(threshold * 100).toFixed(0)}%</span>
                <input
                  type="range"
                  min={0.2}
                  max={0.95}
                  step={0.05}
                  value={threshold}
                  disabled={!canControl}
                  onChange={(e) => setThreshold(Number(e.target.value))}
                  className="h-10 accent-primary"
                />
              </label>
              <Button
                variant="secondary"
                className="mt-2 w-full"
                disabled={!canControl}
                onClick={() => sendCommand("CONFIG_UPDATE", { detection_conf_threshold: threshold })}
              >
                Apply threshold
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader className="flex-row flex-wrap items-center justify-between gap-2 pb-2">
          <div>
            <CardTitle>Detection History</CardTitle>
            <CardDescription>Source: {source} only.</CardDescription>
          </div>
          <select
            aria-label="Filter detections by category"
            value={filterCat}
            onChange={(e) => setFilterCat(e.target.value)}
            className="min-h-12 rounded-lg border border-border-subtle bg-surface px-3 text-sm font-semibold text-ink"
          >
            <option value="">All categories</option>
            <option value="weed">Weeds only</option>
            <option value="person">Person alerts</option>
          </select>
        </CardHeader>
        <CardContent>
          <div className="flex flex-col gap-2">
            {historyQuery.data?.map((d) => (
              <div key={d.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border-subtle px-3 py-2 text-xs">
                <div className="flex flex-wrap items-center gap-2">
                  <StateBadge
                    tone={d.category === "person" ? "danger" : "warning"}
                    label={d.class_label}
                  />
                  <span className="tabular-nums font-bold">{(d.confidence * 100).toFixed(0)}%</span>
                  {d.in_spray_zone && <span className="text-ink-muted">In spray zone</span>}
                  {d.follow_up_verified_removed === true && <span className="font-semibold text-ok">Verified removed</span>}
                  {d.follow_up_verified_removed === false && <span className="font-semibold text-warning">Still present</span>}
                </div>
                <span className="tabular-nums text-ink-muted">{formatLocalTime(d.detected_at)}</span>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
