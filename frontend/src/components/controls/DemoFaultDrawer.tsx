import { useState } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import { FlaskConical, X } from "lucide-react";
import { apiRequest } from "@/api/client";
import { Button } from "@/components/ui/button";
import { useAuthStore } from "@/stores/authStore";
import { useLiveStore } from "@/stores/liveStore";
import { useSystemStore } from "@/stores/systemStore";

const FAULT_LIST = [
  { key: "connection_loss", label: "Connection Loss", desc: "Drops ESP32 link & triggers safety stop" },
  { key: "low_battery", label: "Critical Battery (12%)", desc: "Stops spray/weeder & blocks AUTO mode" },
  { key: "empty_tank", label: "Empty Tank (0 L)", desc: "Stops pump & blocks spraying" },
  { key: "obstacle", label: "Front Obstacle (32 cm)", desc: "Halts forward motion" },
  { key: "person_detected", label: "Person Detected", desc: "Blocks sprayer & weeder immediately" },
  { key: "actuator_fault", label: "FR Actuator Fault", desc: "Enters FAULT & locks clearance" },
  { key: "unconfirmed_estop", label: "Unconfirmed E-Stop", desc: "Drops E-Stop ack to test 1 s retry warning" },
  { key: "ai_failure", label: "AI Feed Failure", desc: "Freezes vision & ends AUTO spray/weed" },
];

export function DemoFaultDrawer() {
  const [open, setOpen] = useState(false);
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const health = useSystemStore((s) => s.health);
  const user = useAuthStore((s) => s.user);
  const faults = useLiveStore((s) => s.faults);
  const setFaults = useLiveStore((s) => s.setFaults);
  const applyTick = useLiveStore((s) => s.applyTick);

  const canInject = health?.operating_mode === "demo" && (user?.role === "admin" || user?.role === "operator");
  if (!canInject) return null;

  const activeCount = Object.values(faults).filter(Boolean).length;

  async function toggleFault(key: string, nextActive: boolean) {
    setBusyKey(key);
    try {
      const res = await apiRequest<{ faults: Record<string, boolean>; telemetry: unknown }>(`/api/v1/demo/faults/${key}`, {
        method: "POST",
        body: JSON.stringify({ active: nextActive }),
      });
      setFaults(res.faults);
      if (res.telemetry) {
        applyTick({ telemetry: res.telemetry as never });
      }
    } finally {
      setBusyKey(null);
    }
  }

  return (
    <Dialog.Root open={open} onOpenChange={setOpen}>
      <Dialog.Trigger asChild>
        <Button variant="secondary" size="sm" className="border-warning-border bg-warning-bg text-warning hover:bg-warning-bg/80">
          <FlaskConical className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span className="hidden sm:inline">Demo Faults</span>
          {activeCount > 0 && (
            <span className="rounded-full bg-warning-solid px-1.5 py-0.5 text-[11px] font-bold text-white">
              {activeCount}
            </span>
          )}
        </Button>
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/45" />
        <Dialog.Content className="fixed inset-y-0 right-0 z-50 flex w-full max-w-sm flex-col border-l border-border-subtle bg-surface p-5 shadow-2xl">
          <div className="flex items-center justify-between border-b border-border-subtle pb-3">
            <div>
              <Dialog.Title className="flex items-center gap-2 text-base font-bold text-ink">
                <FlaskConical className="h-5 w-5 text-warning" aria-hidden="true" />
                <span>Demo Fault Injection</span>
              </Dialog.Title>
              <Dialog.Description className="text-xs text-ink-muted">
                Simulated only — disabled in REAL HARDWARE mode.
              </Dialog.Description>
            </div>
            <Dialog.Close asChild>
              <button type="button" aria-label="Close fault drawer" className="flex min-h-12 min-w-12 items-center justify-center rounded-lg hover:bg-surface-muted cursor-pointer">
                <X className="h-5 w-5" />
              </button>
            </Dialog.Close>
          </div>
          <div className="mt-4 flex flex-1 flex-col gap-2.5 overflow-y-auto">
            {FAULT_LIST.map((f) => {
              const active = Boolean(faults[f.key]);
              return (
                <div
                  key={f.key}
                  className={`flex items-center justify-between gap-3 rounded-xl border p-3 ${
                    active ? "border-warning-border bg-warning-bg" : "border-border-subtle bg-surface-muted/40"
                  }`}
                >
                  <div className="min-w-0">
                    <p className="text-sm font-bold text-ink">{f.label}</p>
                    <p className="text-xs text-ink-muted">{f.desc}</p>
                  </div>
                  <Button
                    size="sm"
                    variant={active ? "warning" : "secondary"}
                    disabled={busyKey === f.key}
                    onClick={() => toggleFault(f.key, !active)}
                  >
                    {active ? "Clear" : "Inject"}
                  </Button>
                </div>
              );
            })}
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
