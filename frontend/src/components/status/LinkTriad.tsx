import { StateBadge, type SemanticTone } from "@/components/status/StateBadge";
import type { LinkState } from "@/lib/types";

function mapLink(state: LinkState | "offline"): { tone: SemanticTone; label: string } {
  if (state === "connected") return { tone: "ok", label: "Connected" };
  if (state === "stale") return { tone: "warning", label: "Stale" };
  return { tone: "offline", label: "Disconnected" };
}

interface LinkTriadProps {
  appToServer: "connected" | "disconnected";
  serverToEsp32: LinkState;
  serverToPi: LinkState;
}

export function LinkTriad({ appToServer, serverToEsp32, serverToPi }: LinkTriadProps) {
  const items = [
    { name: "App ↔ Server", ...mapLink(appToServer === "connected" ? "connected" : "disconnected") },
    { name: "Server ↔ ESP32", ...mapLink(serverToEsp32) },
    { name: "Server ↔ Pi AI", ...mapLink(serverToPi) },
  ];

  return (
    <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
      {items.map((item) => (
        <div
          key={item.name}
          className="flex items-center justify-between gap-2 rounded-lg border border-border-subtle bg-surface-muted/60 px-3 py-2.5"
        >
          <span className="text-xs font-semibold text-ink">{item.name}</span>
          <StateBadge tone={item.tone} label={item.label} />
        </div>
      ))}
    </div>
  );
}
