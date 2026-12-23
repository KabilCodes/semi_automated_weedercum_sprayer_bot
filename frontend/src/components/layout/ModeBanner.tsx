import { AlertTriangle, ShieldCheck, WifiOff } from "lucide-react";
import { useSystemStore } from "@/stores/systemStore";

export function ModeBanner() {
  const health = useSystemStore((s) => s.health);
  const serverReachable = useSystemStore((s) => s.serverReachable);

  if (!serverReachable) {
    return (
      <div
        role="alert"
        className="flex w-full items-center justify-center gap-2 border-b border-danger-border bg-danger-bg px-3 py-2 text-center text-xs font-bold text-danger-dark sm:text-sm"
      >
        <WifiOff className="h-4 w-4 shrink-0" aria-hidden="true" />
        <span>SERVER UNREACHABLE — Live data unavailable. Controls disabled.</span>
      </div>
    );
  }

  const mode = health?.operating_mode;
  if (!mode) {
    return (
      <div className="flex w-full items-center justify-center gap-2 border-b border-border-subtle bg-surface-muted px-3 py-2 text-center text-xs font-semibold text-ink sm:text-sm">
        <span>Checking server operating mode…</span>
      </div>
    );
  }

  if (mode === "demo") {
    return (
      <div
        role="status"
        aria-live="polite"
        className="flex w-full items-center justify-center gap-2 border-b-2 border-warning-border bg-warning-bg px-3 py-2 text-center text-xs font-bold tracking-wide text-warning sm:text-sm"
      >
        <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
        <span>
          DEMO MODE — Simulated environment (no physical robot connected)
        </span>
      </div>
    );
  }

  return (
    <div
      role="status"
      aria-live="polite"
      className="flex w-full items-center justify-center gap-2 border-b-2 border-accent bg-primary px-3 py-2 text-center text-xs font-bold tracking-wide text-white sm:text-sm"
    >
      <ShieldCheck className="h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
      <span>
        REAL HARDWARE MODE — Hardware source only (no simulated fallback)
      </span>
    </div>
  );
}
