import { useEffect } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
import { apiRequest, bindAuthHandlers, performRefresh } from "@/api/client";
import { AppShell } from "@/components/layout/AppShell";
import type { HealthResponse } from "@/lib/types";
import { ForgotPasswordPage } from "@/pages/auth/ForgotPasswordPage";
import { LoginPage } from "@/pages/auth/LoginPage";
import { RegisterPage } from "@/pages/auth/RegisterPage";
import { ResetPasswordPage } from "@/pages/auth/ResetPasswordPage";
import { BatterySolarPage } from "@/pages/BatterySolarPage";
import { ClearancePage } from "@/pages/ClearancePage";
import { DashboardPage } from "@/pages/DashboardPage";
import { LiveMonitoringPage } from "@/pages/LiveMonitoringPage";
import { ReportsPage } from "@/pages/ReportsPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { SprayerControlPage } from "@/pages/SprayerControlPage";
import { WeedDetectionPage } from "@/pages/WeedDetectionPage";
import { WeederControlPage } from "@/pages/WeederControlPage";
import { hasSessionHint, useAuthStore } from "@/stores/authStore";
import { useSystemStore } from "@/stores/systemStore";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { retry: 1, refetchOnWindowFocus: false },
  },
});

function RequireAuth({ children }: { children: React.ReactNode }) {
  const user = useAuthStore((s) => s.user);
  const initialized = useAuthStore((s) => s.initialized);

  if (!initialized) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-canvas text-ink">
        <div className="flex items-center gap-2 text-sm font-semibold">
          <Loader2 className="h-5 w-5 animate-spin text-primary" aria-hidden="true" />
          <span>Restoring session…</span>
        </div>
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}

function Bootstrapper({ children }: { children: React.ReactNode }) {
  const setSession = useAuthStore((s) => s.setSession);
  const clearSession = useAuthStore((s) => s.clearSession);
  const setHealth = useSystemStore((s) => s.setHealth);
  const setServerError = useSystemStore((s) => s.setServerError);

  useEffect(() => {
    bindAuthHandlers({
      getAccessToken: () => useAuthStore.getState().accessToken,
      onRefreshed: (auth) => useAuthStore.getState().setSession(auth),
      onAuthLost: () => useAuthStore.getState().clearSession(),
    });

    let active = true;
    (async () => {
      if (!hasSessionHint()) {
        clearSession();
        return;
      }
      const refreshed = await performRefresh();
      if (!active) return;
      if (refreshed) {
        setSession(refreshed);
      } else {
        clearSession();
      }
    })();

    const loadHealth = async () => {
      try {
        const res = await apiRequest<HealthResponse>("/api/v1/health", {
          skipAuth: true,
          retryOn401: false,
        });
        if (active) setHealth(res);
      } catch {
        if (active) setServerError("Server unreachable");
      }
    };

    loadHealth();
    const timer = window.setInterval(loadHealth, 10000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [clearSession, setHealth, setServerError, setSession]);

  return <>{children}</>;
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Bootstrapper>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route path="/forgot-password" element={<ForgotPasswordPage />} />
            <Route path="/reset-password" element={<ResetPasswordPage />} />

            <Route
              path="/"
              element={
                <RequireAuth>
                  <AppShell />
                </RequireAuth>
              }
            >
              <Route index element={<DashboardPage />} />
              <Route path="live" element={<LiveMonitoringPage />} />
              <Route path="detect" element={<WeedDetectionPage />} />
              <Route path="sprayer" element={<SprayerControlPage />} />
              <Route path="weeder" element={<WeederControlPage />} />
              <Route path="clearance" element={<ClearancePage />} />
              <Route path="battery" element={<BatterySolarPage />} />
              <Route path="reports" element={<ReportsPage />} />
              <Route path="settings" element={<SettingsPage />} />
            </Route>

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Bootstrapper>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
