import { CheckCircle2, Clock, OctagonX, XCircle } from "lucide-react";
import { useLiveStore } from "@/stores/liveStore";

export function CommandStatusPill() {
  const feedback = useLiveStore((s) => s.lastFeedback);
  if (!feedback) return null;

  const isOk = feedback.lifecycle === "COMPLETED";
  const isPending = feedback.lifecycle === "PENDING";
  const Icon = isOk ? CheckCircle2 : isPending ? Clock : feedback.lifecycle === "TIMED_OUT" ? XCircle : OctagonX;
  const styles = isOk
    ? "border-ok-border bg-ok-bg text-ok"
    : isPending
      ? "border-border-subtle bg-surface-muted text-ink"
      : "border-danger-border bg-danger-bg text-danger-dark";

  return (
    <div
      role="status"
      aria-live="polite"
      className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-xs font-semibold sm:text-sm ${styles}`}
    >
      <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
      <span className="font-mono text-[11px] uppercase">{feedback.lifecycle}</span>
      <span className="truncate">{feedback.message}</span>
    </div>
  );
}
