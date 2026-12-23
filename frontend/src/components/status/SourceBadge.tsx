import { Cpu, FlaskConical } from "lucide-react";
import type { DataSource } from "@/lib/types";
import { cn } from "@/lib/utils";

export function SourceBadge({ source, className }: { source: DataSource; className?: string }) {
  const isSim = source === "simulated";
  const Icon = isSim ? FlaskConical : Cpu;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-xs font-bold uppercase tracking-wide",
        isSim
          ? "border-warning-border bg-warning-bg text-warning"
          : "border-ok-border bg-ok-bg text-ok",
        className,
      )}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{isSim ? "Simulated" : "Hardware"}</span>
    </span>
  );
}
