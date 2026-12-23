import {
  AlertTriangle,
  CheckCircle2,
  HelpCircle,
  OctagonX,
  WifiOff,
} from "lucide-react";
import { cn } from "@/lib/utils";

export type SemanticTone = "ok" | "warning" | "danger" | "offline" | "neutral";

const toneStyles: Record<SemanticTone, string> = {
  ok: "bg-ok-bg text-ok border-ok-border",
  warning: "bg-warning-bg text-warning border-warning-border",
  danger: "bg-danger-bg text-danger-dark border-danger-border",
  offline: "bg-offline-bg text-offline border-offline-border",
  neutral: "bg-surface-muted text-ink border-border-subtle",
};

const toneIcons = {
  ok: CheckCircle2,
  warning: AlertTriangle,
  danger: OctagonX,
  offline: WifiOff,
  neutral: HelpCircle,
};

interface StateBadgeProps {
  tone: SemanticTone;
  label: string;
  className?: string;
}

/** Always combines icon + text + high-contrast border/bg so state is never conveyed by color alone. */
export function StateBadge({ tone, label, className }: StateBadgeProps) {
  const Icon = toneIcons[tone];
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-semibold leading-tight",
        toneStyles[tone],
        className,
      )}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{label}</span>
    </span>
  );
}
