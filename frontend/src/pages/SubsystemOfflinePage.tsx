import { AlertTriangle, WifiOff, type LucideIcon } from "lucide-react";
import { StateBadge } from "@/components/status/StateBadge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

interface SubsystemOfflinePageProps {
  title: string;
  description: string;
  icon: LucideIcon;
  primaryStatus: string;
  reason: string;
  safetyNote: string;
  extraNote?: string;
}

/** Honest disconnected/no-data operational panel used whenever live transport or model is absent. */
export function SubsystemOfflinePage({
  title,
  description,
  icon: Icon,
  primaryStatus,
  reason,
  safetyNote,
  extraNote,
}: SubsystemOfflinePageProps) {
  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-primary text-white">
            <Icon className="h-5 w-5 text-accent" aria-hidden="true" />
          </span>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-ink">{title}</h1>
            <p className="mt-0.5 text-sm text-ink-muted">{description}</p>
          </div>
        </div>
        <StateBadge tone="offline" label={primaryStatus} />
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <WifiOff className="h-5 w-5 text-offline" aria-hidden="true" />
            <span>No live data available</span>
          </CardTitle>
          <CardDescription>{reason}</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          <div className="flex items-start gap-2.5 rounded-lg border border-warning-border bg-warning-bg p-3.5 text-sm text-warning">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
            <div>
              <p className="font-bold">Controls interlocked for safety</p>
              <p className="mt-0.5">{safetyNote}</p>
            </div>
          </div>
          {extraNote && (
            <p className="text-sm text-ink-muted">{extraNote}</p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
