import { Clock, HelpCircle, MinusCircle } from "lucide-react";
import { formatTimeHms } from "@/lib/utils";

interface FreshnessChipProps {
  lastSeenIso?: string | null;
  staleAfterMs?: number;
  notAvailable?: boolean;
  estimatedMethod?: string;
}

export function FreshnessChip({
  lastSeenIso,
  staleAfterMs = 2000,
  notAvailable = false,
  estimatedMethod,
}: FreshnessChipProps) {
  if (notAvailable) {
    return (
      <span className="inline-flex items-center gap-1 text-xs font-medium text-ink-muted">
        <MinusCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>Not available</span>
      </span>
    );
  }
  if (!lastSeenIso) {
    return (
      <span className="inline-flex items-center gap-1 text-xs font-medium text-ink-muted">
        <HelpCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>No data</span>
      </span>
    );
  }

  const ageMs = Date.now() - new Date(lastSeenIso).getTime();
  const isStale = Number.isNaN(ageMs) || ageMs > staleAfterMs;
  if (isStale) {
    return (
      <span className="inline-flex items-center gap-1 text-xs font-semibold text-warning">
        <Clock className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>Stale (last seen {formatTimeHms(lastSeenIso)})</span>
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 text-xs font-medium text-ok">
      <Clock className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{estimatedMethod ? `Estimated (${estimatedMethod})` : `Live · ${formatTimeHms(lastSeenIso)}`}</span>
    </span>
  );
}
