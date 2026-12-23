import { useState } from "react";
import { AlertOctagon, OctagonX, RotateCcw, X } from "lucide-react";
import { apiRequest, ApiError } from "@/api/client";
import { ConfirmSafetyDialog } from "@/components/controls/ConfirmSafetyDialog";
import { Button } from "@/components/ui/button";
import type { EstopApiResponse } from "@/lib/types";
import { useAuthStore } from "@/stores/authStore";
import { useLiveStore } from "@/stores/liveStore";
import { useSystemStore } from "@/stores/systemStore";

export function FixedEstop() {
  const user = useAuthStore((s) => s.user);
  const health = useSystemStore((s) => s.health);
  const serverReachable = useSystemStore((s) => s.serverReachable);
  const estopState = useSystemStore((s) => s.estopState);
  const estopMessage = useSystemStore((s) => s.estopMessage);
  const estopGuidance = useSystemStore((s) => s.estopGuidance);
  const setEstopStatus = useSystemStore((s) => s.setEstopStatus);
  const clearEstopNotice = useSystemStore((s) => s.clearEstopNotice);
  const estopPayload = useLiveStore((s) => s.estopPayload);
  const telemetry = useLiveStore((s) => s.telemetry);
  const [resetOpen, setResetOpen] = useState(false);

  const canStop = user?.role === "admin" || user?.role === "operator";
  const robotId = health?.default_robot_id ?? "agri-01";
  const isLatched = Boolean(estopPayload?.latched || telemetry?.estop_latched);

  async function handleEstop() {
    if (!canStop) return;
    if (!serverReachable) {
      setEstopStatus(
        "NOT_SENT_OFFLINE",
        "Command could not be sent — server is unreachable.",
        "Press the physical stop button on the robot.",
      );
      return;
    }

    setEstopStatus("REQUESTED", "Emergency stop requested — awaiting robot confirmation…");
    try {
      const res = await apiRequest<EstopApiResponse>(`/api/v1/robots/${robotId}/estop`, {
        method: "POST",
      });
      if (res.confirmed) {
        setEstopStatus("CONFIRMED", res.message, res.guidance);
      } else {
        setEstopStatus("NOT_CONFIRMED", res.message, res.guidance);
      }
    } catch (err) {
      if (err instanceof ApiError && err.status === 503 && err.data && typeof err.data === "object") {
        const body = err.data as Partial<EstopApiResponse>;
        setEstopStatus(
          "NOT_SENT_OFFLINE",
          body.message ?? "Emergency stop command could not be sent: robot link is offline.",
          body.guidance ?? "Press the physical stop button on the robot.",
        );
      } else if (err instanceof ApiError && err.status === 0) {
        setEstopStatus(
          "NOT_SENT_OFFLINE",
          "Command could not be sent — network unavailable.",
          "Press the physical stop button on the robot.",
        );
      } else {
        const msg = err instanceof Error ? err.message : "Unexpected error sending emergency stop.";
        setEstopStatus(
          "NOT_CONFIRMED",
          `NOT CONFIRMED: ${msg}`,
          "Press the physical stop button on the robot.",
        );
      }
    }
  }

  async function handleConfirmedReset() {
    try {
      await apiRequest(`/api/v1/robots/${robotId}/estop/reset`, {
        method: "POST",
        body: JSON.stringify({ confirmed: true }),
      });
      clearEstopNotice();
    } catch (err) {
      const msg = err instanceof ApiError ? err.detail : "Reset rejected.";
      setEstopStatus("NOT_CONFIRMED", msg, "Release the physical button and clear active faults first.");
    }
  }

  return (
    <>
      {(estopState !== "IDLE" || isLatched) && (
        <div
          role="alert"
          aria-live="assertive"
          className="fixed inset-x-0 top-10 z-50 mx-auto max-w-2xl px-3 sm:top-12"
        >
          <div className="flex items-start gap-3 rounded-xl border-2 border-danger bg-danger-bg p-3.5 text-danger-dark shadow-lg">
            <AlertOctagon className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
            <div className="min-w-0 flex-1 text-sm">
              <p className="font-bold">
                {estopState === "NOT_SENT_OFFLINE"
                  ? "E-STOP NOT SENT (OFFLINE)"
                  : estopState === "NOT_CONFIRMED"
                    ? "E-STOP NOT CONFIRMED"
                    : estopState === "REQUESTED"
                      ? "E-STOP REQUESTED"
                      : "E-STOP CONFIRMED — ALL OUTPUTS LATCHED OFF"}
              </p>
              <p className="mt-0.5 font-medium">
                {estopMessage ?? "Robot reported emergency stop latched. All motion and tools are OFF."}
              </p>
              {estopGuidance && <p className="mt-1 font-bold underline">{estopGuidance}</p>}
              {canStop && isLatched && (
                <Button
                  size="sm"
                  variant="secondary"
                  className="mt-2.5 border-danger text-danger-dark"
                  onClick={() => setResetOpen(true)}
                >
                  <RotateCcw className="h-4 w-4" aria-hidden="true" />
                  <span>Reset E-Stop to IDLE</span>
                </Button>
              )}
            </div>
            {!isLatched && (
              <button
                type="button"
                onClick={clearEstopNotice}
                aria-label="Dismiss emergency stop notice"
                className="flex min-h-12 min-w-12 shrink-0 items-center justify-center rounded-lg hover:bg-danger/10 cursor-pointer"
              >
                <X className="h-5 w-5" aria-hidden="true" />
              </button>
            )}
          </div>
        </div>
      )}

      <ConfirmSafetyDialog
        open={resetOpen}
        onOpenChange={setResetOpen}
        title="Reset Emergency Stop?"
        description="Confirm that the physical stop button is released, the area around the robot is clear, and all active faults are resolved. The robot will return to IDLE with all outputs OFF."
        confirmLabel="Confirm Reset to IDLE"
        tone="warning"
        onConfirm={handleConfirmedReset}
      />

      {/* Fixed high-contrast E-Stop control visible on every authenticated screen */}
      <div className="fixed right-3 bottom-20 z-40 md:right-5 md:bottom-5">
        {canStop ? (
          <button
            type="button"
            onClick={handleEstop}
            data-testid="fixed-estop-button"
            aria-label="Emergency Stop — press immediately to stop robot"
            className="flex min-h-14 min-w-[124px] items-center justify-center gap-2 rounded-full border-2 border-white bg-danger px-5 py-3 text-sm font-extrabold uppercase tracking-wider text-white shadow-xl transition-colors hover:bg-danger-dark active:scale-[0.98] cursor-pointer"
          >
            <OctagonX className="h-5 w-5 shrink-0" aria-hidden="true" />
            <span>E-STOP</span>
          </button>
        ) : (
          <div
            data-testid="fixed-estop-readonly"
            className="flex min-h-12 items-center gap-1.5 rounded-full border border-border-subtle bg-surface px-3.5 py-2 text-xs font-semibold text-ink-muted shadow-md"
            title="Viewer accounts are strictly read-only and cannot trigger emergency stop."
          >
            <OctagonX className="h-4 w-4 shrink-0 text-ink-muted" aria-hidden="true" />
            <span>E-STOP (Read-only)</span>
          </div>
        )}
      </div>
    </>
  );
}
