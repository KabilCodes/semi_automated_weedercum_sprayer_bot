import { useEffect, useState } from "react";
import { apiRequest } from "@/api/client";
import { useLiveStore } from "@/stores/liveStore";
import { useSystemStore } from "@/stores/systemStore";

interface SimulatedCameraFeedProps {
  className?: string;
}

export function SimulatedCameraFeed({ className = "" }: SimulatedCameraFeedProps) {
  const health = useSystemStore((s) => s.health);
  const robotId = health?.default_robot_id ?? "agri-01";
  const aiStatus = useLiveStore((s) => s.aiStatus);
  const [ticket, setTicket] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    apiRequest<{ ticket: string; source: string }>(`/api/v1/robots/${robotId}/camera/ticket`, {
      method: "POST",
    })
      .then((res) => {
        if (active) setTicket(res.ticket);
      })
      .catch(() => {
        if (active) setError("Camera stream unavailable.");
      });
    return () => {
      active = false;
    };
  }, [robotId]);

  if (health?.operating_mode !== "demo") {
    return (
      <div className={`flex aspect-video items-center justify-center rounded-xl border border-border-subtle bg-surface-muted p-4 text-center text-sm text-ink-muted ${className}`}>
        Real hardware camera feed offline (Raspberry Pi stream not configured).
      </div>
    );
  }

  if (error || !ticket) {
    return (
      <div className={`flex aspect-video items-center justify-center rounded-xl border border-border-subtle bg-surface-muted p-4 text-sm text-ink-muted ${className}`}>
        {error ?? "Connecting camera stream…"}
      </div>
    );
  }

  return (
    <div className={`relative overflow-hidden rounded-xl border border-border-subtle bg-black ${className}`}>
      <img
        src={`/api/v1/robots/${robotId}/camera/stream?ticket=${encodeURIComponent(ticket)}`}
        alt="Simulated front robot camera feed"
        className="aspect-video w-full object-cover"
      />
      <div className="absolute right-2 top-2 rounded-md bg-black/75 px-2 py-1 font-mono text-[11px] font-semibold text-white">
        {aiStatus?.online ? `${aiStatus.fps.toFixed(0)} FPS · ~${aiStatus.last_frame_age_ms}ms` : "AI OFFLINE"}
      </div>
    </div>
  );
}
