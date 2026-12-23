import { useCallback, useState } from "react";
import { apiRequest, ApiError } from "@/api/client";
import { type LiveTelemetry, useLiveStore } from "@/stores/liveStore";
import { useSystemStore } from "@/stores/systemStore";

interface CommandApiResult {
  command: { command_id: string; type: string };
  ack: { lifecycle: "COMPLETED" | "REJECTED" | "FAILED"; reason?: string | null };
  telemetry: LiveTelemetry | null;
}

export function useRobotCommand() {
  const health = useSystemStore((s) => s.health);
  const setFeedback = useLiveStore((s) => s.setFeedback);
  const applyTick = useLiveStore((s) => s.applyTick);
  const [busy, setBusy] = useState(false);

  const robotId = health?.default_robot_id ?? "agri-01";

  const sendCommand = useCallback(
    async (type: string, params: Record<string, unknown> = {}, ttl_ms = 2500): Promise<CommandApiResult | null> => {
      setBusy(true);
      setFeedback({ type, lifecycle: "PENDING", message: `Sending ${type}…`, timestamp: Date.now() });
      try {
        const res = await apiRequest<CommandApiResult>(`/api/v1/robots/${robotId}/commands`, {
          method: "POST",
          body: JSON.stringify({ type, params, ttl_ms }),
        });
        if (res.telemetry) {
          applyTick({ telemetry: res.telemetry });
        }
        setFeedback({
          type,
          lifecycle: res.ack.lifecycle,
          message: res.ack.reason || `${type} ${res.ack.lifecycle.toLowerCase()}.`,
          timestamp: Date.now(),
        });
        return res;
      } catch (err) {
        const detail = err instanceof ApiError ? err.detail : "Command failed or timed out.";
        setFeedback({ type, lifecycle: "REJECTED", message: detail, timestamp: Date.now() });
        return null;
      } finally {
        setBusy(false);
      }
    },
    [applyTick, robotId, setFeedback],
  );

  return { sendCommand, busy, robotId };
}
