import { create } from "zustand";
import type { AuthResponse, UserSummary } from "@/lib/types";

interface AuthState {
  user: UserSummary | null;
  accessToken: string | null;
  initialized: boolean;
  setSession: (auth: AuthResponse) => void;
  clearSession: () => void;
  setInitialized: (value: boolean) => void;
}

const SESSION_HINT_KEY = "ag_has_session";

function writeSessionHint(present: boolean): void {
  try {
    if (present) {
      window.localStorage.setItem(SESSION_HINT_KEY, "1");
    } else {
      window.localStorage.removeItem(SESSION_HINT_KEY);
    }
  } catch {
    // Ignore storage errors
  }
}

export function hasSessionHint(): boolean {
  try {
    return window.localStorage.getItem(SESSION_HINT_KEY) === "1";
  } catch {
    return false;
  }
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  accessToken: null,
  initialized: false,
  setSession: (auth) => {
    writeSessionHint(true);
    set({
      user: auth.user,
      accessToken: auth.access_token,
      initialized: true,
    });
  },
  clearSession: () => {
    writeSessionHint(false);
    set({
      user: null,
      accessToken: null,
      initialized: true,
    });
  },
  setInitialized: (value) => set({ initialized: value }),
}));
