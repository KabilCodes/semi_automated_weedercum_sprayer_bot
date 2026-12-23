import { create } from "zustand";
import type { HealthResponse } from "@/lib/types";

export type EstopUiState =
  | "IDLE"
  | "REQUESTED"
  | "CONFIRMED"
  | "NOT_CONFIRMED"
  | "NOT_SENT_OFFLINE";

interface SystemState {
  health: HealthResponse | null;
  serverReachable: boolean;
  lastHealthError: string | null;
  estopState: EstopUiState;
  estopMessage: string | null;
  estopGuidance: string | null;
  setHealth: (health: HealthResponse) => void;
  setServerError: (message: string) => void;
  setEstopStatus: (state: EstopUiState, message: string | null, guidance?: string | null) => void;
  clearEstopNotice: () => void;
}

export const useSystemStore = create<SystemState>((set) => ({
  health: null,
  serverReachable: true,
  lastHealthError: null,
  estopState: "IDLE",
  estopMessage: null,
  estopGuidance: null,
  setHealth: (health) =>
    set({
      health,
      serverReachable: true,
      lastHealthError: null,
    }),
  setServerError: (message) =>
    set({
      serverReachable: false,
      lastHealthError: message,
    }),
  setEstopStatus: (estopState, estopMessage, estopGuidance = null) =>
    set({ estopState, estopMessage, estopGuidance }),
  clearEstopNotice: () =>
    set({ estopState: "IDLE", estopMessage: null, estopGuidance: null }),
}));
