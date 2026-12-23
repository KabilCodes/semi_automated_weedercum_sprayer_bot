import { useEffect } from "react";
import { apiRequest, getApiBaseUrl } from "@/api/client";
import { useAuthStore } from "@/stores/authStore";
import { type RobotStateSnapshot, useLiveStore } from "@/stores/liveStore";
import { useSystemStore } from "@/stores/systemStore";

export function useRobotSocket() {
  const user = useAuthStore((s) => s.user);
  const accessToken = useAuthStore((s) => s.accessToken);
  const robotId = useSystemStore((s) => s.health?.default_robot_id ?? "agri-01");
  const applyTick = useLiveStore((s) => s.applyTick);
  const setWsConnected = useLiveStore((s) => s.setWsConnected);
  const setFaults = useLiveStore((s) => s.setFaults);

  useEffect(() => {
    if (!user || !accessToken) return;
    let active = true;
    let ws: WebSocket | null = null;
    let reconnectTimer: number | null = null;

    // Initial REST snapshot for instant paint
    apiRequest<RobotStateSnapshot>(`/api/v1/robots/${robotId}/state`)
      .then((snap) => {
        if (!active) return;
        applyTick(snap);
        if (snap.faults) setFaults(snap.faults);
      })
      .catch(() => {});

    const connect = () => {
      if (!active) return;
      const base = getApiBaseUrl();
      let wsUrl: string;
      if (base) {
        wsUrl = `${base.replace(/^http/, "ws")}/ws/robots/${robotId}?token=${encodeURIComponent(accessToken)}`;
      } else {
        const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
        wsUrl = `${proto}//${window.location.host}/ws/robots/${robotId}?token=${encodeURIComponent(accessToken)}`;
      }

      ws = new WebSocket(wsUrl);
      ws.onopen = () => {
        if (active) setWsConnected(true);
      };
      ws.onmessage = (event) => {
        if (!active) return;
        try {
          const data = JSON.parse(event.data) as RobotStateSnapshot;
          applyTick(data);
        } catch {
          // Ignore malformed frame
        }
      };
      ws.onclose = () => {
        if (!active) return;
        setWsConnected(false);
        reconnectTimer = window.setTimeout(connect, 1500);
      };
      ws.onerror = () => {
        ws?.close();
      };
    };

    connect();
    return () => {
      active = false;
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      ws?.close();
    };
  }, [accessToken, applyTick, robotId, setFaults, setWsConnected, user]);
}
