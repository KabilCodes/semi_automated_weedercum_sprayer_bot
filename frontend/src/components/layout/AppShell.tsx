import { useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import * as Dialog from "@radix-ui/react-dialog";
import {
  ChevronLeft,
  ChevronRight,
  Leaf,
  LogOut,
  MoreHorizontal,
  SlidersHorizontal,
  X,
} from "lucide-react";
import { apiRequest } from "@/api/client";
import { DemoFaultDrawer } from "@/components/controls/DemoFaultDrawer";
import { FixedEstop } from "@/components/layout/FixedEstop";
import { ModeBanner } from "@/components/layout/ModeBanner";
import { CONTROL_ITEMS, MORE_ITEMS, NAV_ITEMS } from "@/components/layout/navConfig";
import { StateBadge } from "@/components/status/StateBadge";
import { Button } from "@/components/ui/button";
import { useRobotSocket } from "@/hooks/useRobotSocket";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/stores/authStore";
import { useLiveStore } from "@/stores/liveStore";
import { useSystemStore } from "@/stores/systemStore";

export function AppShell() {
  useRobotSocket();
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [sheetKind, setSheetKind] = useState<"control" | "more" | null>(null);
  const user = useAuthStore((s) => s.user);
  const clearSession = useAuthStore((s) => s.clearSession);
  const health = useSystemStore((s) => s.health);
  const telemetry = useLiveStore((s) => s.telemetry);
  const location = useLocation();
  const navigate = useNavigate();

  const isControlRoute = CONTROL_ITEMS.some((item) => item.path === location.pathname);
  const isMoreRoute = MORE_ITEMS.some((item) => item.path === location.pathname);
  const reportedMode = telemetry?.robot_mode ?? health?.robot_reported_mode ?? null;

  async function handleLogout() {
    try {
      await apiRequest("/api/v1/auth/logout", { method: "POST" });
    } catch {
      // Clear local session regardless of network outcome.
    } finally {
      useLiveStore.getState().reset();
      clearSession();
      navigate("/login", { replace: true });
    }
  }

  return (
    <div className="flex min-h-screen w-full flex-col bg-canvas text-ink">
      <div className="sticky top-0 z-30">
        <ModeBanner />
      </div>

      <div className="flex flex-1 min-w-0">
        <aside
          className={cn(
            "hidden lg:flex lg:flex-col lg:shrink-0 border-r border-border-subtle bg-primary text-white transition-[width] duration-200",
            sidebarCollapsed ? "lg:w-20" : "lg:w-64",
          )}
        >
          <div className="flex h-16 items-center justify-between gap-2 border-b border-white/15 px-3">
            <div className="flex items-center gap-2.5 overflow-hidden">
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-accent text-primary">
                <Leaf className="h-5 w-5" aria-hidden="true" />
              </span>
              {!sidebarCollapsed && (
                <div className="min-w-0">
                  <p className="truncate text-sm font-bold leading-tight">AgriGuardian</p>
                  <p className="truncate text-[11px] text-white/75">{health?.default_robot_id ?? "agri-01"}</p>
                </div>
              )}
            </div>
            <button
              type="button"
              onClick={() => setSidebarCollapsed((c) => !c)}
              aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
              className="flex min-h-12 min-w-12 items-center justify-center rounded-lg text-white/85 hover:bg-white/10 cursor-pointer"
            >
              {sidebarCollapsed ? <ChevronRight className="h-5 w-5" /> : <ChevronLeft className="h-5 w-5" />}
            </button>
          </div>

          <nav aria-label="Main navigation" className="flex flex-1 flex-col gap-1 p-2.5">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.path}
                  to={item.path}
                  end={item.path === "/"}
                  title={sidebarCollapsed ? item.label : undefined}
                  className={({ isActive }) =>
                    cn(
                      "flex min-h-12 items-center gap-3 rounded-lg px-3 text-sm font-medium transition-colors",
                      isActive ? "bg-accent text-primary font-bold" : "text-white/90 hover:bg-white/10",
                      sidebarCollapsed && "justify-center px-2",
                    )
                  }
                >
                  <Icon className="h-5 w-5 shrink-0" aria-hidden="true" />
                  {!sidebarCollapsed && <span className="truncate">{item.label}</span>}
                </NavLink>
              );
            })}
          </nav>

          <div className="border-t border-white/15 p-3">
            {!sidebarCollapsed && user && (
              <div className="mb-2 px-1">
                <p className="truncate text-sm font-semibold">{user.full_name}</p>
                <p className="truncate text-xs text-white/75 capitalize">{user.role}</p>
              </div>
            )}
            <button
              type="button"
              onClick={handleLogout}
              className={cn(
                "flex min-h-12 w-full items-center gap-2.5 rounded-lg px-3 text-sm font-semibold text-white/90 hover:bg-white/10 cursor-pointer",
                sidebarCollapsed && "justify-center px-2",
              )}
              title={sidebarCollapsed ? "Sign out" : undefined}
            >
              <LogOut className="h-5 w-5 shrink-0" aria-hidden="true" />
              {!sidebarCollapsed && <span>Sign out</span>}
            </button>
          </div>
        </aside>

        <aside className="hidden md:flex lg:hidden md:w-20 md:shrink-0 md:flex-col border-r border-border-subtle bg-primary text-white">
          <div className="flex h-16 items-center justify-center border-b border-white/15">
            <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-accent text-primary">
              <Leaf className="h-5 w-5" aria-hidden="true" />
            </span>
          </div>
          <nav aria-label="Tablet navigation" className="flex flex-1 flex-col items-center gap-1 p-2">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.path}
                  to={item.path}
                  end={item.path === "/"}
                  title={item.label}
                  aria-label={item.label}
                  className={({ isActive }) =>
                    cn(
                      "flex min-h-12 min-w-12 flex-col items-center justify-center gap-0.5 rounded-lg px-1 py-1 text-[10px] font-medium transition-colors",
                      isActive ? "bg-accent text-primary font-bold" : "text-white/90 hover:bg-white/10",
                    )
                  }
                >
                  <Icon className="h-5 w-5 shrink-0" aria-hidden="true" />
                  <span className="max-w-full truncate">{item.shortLabel}</span>
                </NavLink>
              );
            })}
          </nav>
          <div className="border-t border-white/15 p-2">
            <button
              type="button"
              onClick={handleLogout}
              aria-label="Sign out"
              title="Sign out"
              className="flex min-h-12 min-w-12 w-full items-center justify-center rounded-lg text-white/90 hover:bg-white/10 cursor-pointer"
            >
              <LogOut className="h-5 w-5" aria-hidden="true" />
            </button>
          </div>
        </aside>

        <div className="flex min-w-0 flex-1 flex-col">
          <header className="flex min-h-16 flex-wrap items-center justify-between gap-2 border-b border-border-subtle bg-surface px-4 py-2">
            <div className="flex min-w-0 items-center gap-2.5">
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary text-white md:hidden">
                <Leaf className="h-4 w-4 text-accent" aria-hidden="true" />
              </span>
              <div className="min-w-0">
                <p className="truncate text-sm font-bold text-ink sm:text-base">
                  {health?.robot_name ?? "AgriGuardian Prototype"}
                </p>
                <p className="truncate text-xs text-ink-muted">
                  Robot mode:{" "}
                  <span className="font-bold text-ink">
                    {reportedMode ?? "No data (robot offline)"}
                  </span>
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <DemoFaultDrawer />
              {user && (
                <StateBadge
                  tone="neutral"
                  label={user.role.toUpperCase()}
                  className="hidden sm:inline-flex"
                />
              )}
              <Button
                variant="secondary"
                size="sm"
                onClick={handleLogout}
                className="md:hidden"
                aria-label="Sign out"
              >
                <LogOut className="h-4 w-4" aria-hidden="true" />
                <span className="sr-only">Sign out</span>
              </Button>
            </div>
          </header>

          <main className="flex-1 min-w-0 px-3 py-4 pb-28 sm:px-6 sm:py-6 md:pb-24">
            <div className="mx-auto w-full max-w-6xl min-w-0">
              <Outlet />
            </div>
          </main>
        </div>
      </div>

      <nav
        aria-label="Mobile navigation"
        className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-5 border-t border-border-subtle bg-surface px-1 pb-[env(safe-area-inset-bottom)] md:hidden"
      >
        {NAV_ITEMS.slice(0, 3).map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === "/"}
              className={({ isActive }) =>
                cn(
                  "flex min-h-14 flex-col items-center justify-center gap-1 rounded-md text-[11px] font-semibold",
                  isActive ? "text-primary bg-surface-muted" : "text-ink-muted",
                )
              }
            >
              <Icon className="h-5 w-5" aria-hidden="true" />
              <span>{item.shortLabel}</span>
            </NavLink>
          );
        })}

        <button
          type="button"
          onClick={() => setSheetKind("control")}
          className={cn(
            "flex min-h-14 flex-col items-center justify-center gap-1 rounded-md text-[11px] font-semibold cursor-pointer",
            isControlRoute ? "text-primary bg-surface-muted" : "text-ink-muted",
          )}
        >
          <SlidersHorizontal className="h-5 w-5" aria-hidden="true" />
          <span>Control</span>
        </button>

        <button
          type="button"
          onClick={() => setSheetKind("more")}
          className={cn(
            "flex min-h-14 flex-col items-center justify-center gap-1 rounded-md text-[11px] font-semibold cursor-pointer",
            isMoreRoute ? "text-primary bg-surface-muted" : "text-ink-muted",
          )}
        >
          <MoreHorizontal className="h-5 w-5" aria-hidden="true" />
          <span>More</span>
        </button>
      </nav>

      <Dialog.Root open={sheetKind !== null} onOpenChange={(open) => !open && setSheetKind(null)}>
        <Dialog.Portal>
          <Dialog.Overlay className="fixed inset-0 z-50 bg-black/45 md:hidden" />
          <Dialog.Content className="fixed inset-x-0 bottom-0 z-50 rounded-t-2xl border-t border-border-subtle bg-surface p-4 pb-8 shadow-xl md:hidden">
            <div className="mb-3 flex items-center justify-between">
              <Dialog.Title className="text-base font-bold text-ink">
                {sheetKind === "control" ? "Robot Controls" : "System & Reports"}
              </Dialog.Title>
              <Dialog.Close asChild>
                <button
                  type="button"
                  aria-label="Close menu"
                  className="flex min-h-12 min-w-12 items-center justify-center rounded-lg hover:bg-surface-muted cursor-pointer"
                >
                  <X className="h-5 w-5" aria-hidden="true" />
                </button>
              </Dialog.Close>
            </div>
            <div className="flex flex-col gap-2">
              {(sheetKind === "control" ? CONTROL_ITEMS : MORE_ITEMS).map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.path}
                    to={item.path}
                    onClick={() => setSheetKind(null)}
                    className={({ isActive }) =>
                      cn(
                        "flex min-h-12 items-center gap-3 rounded-lg border px-4 text-sm font-semibold",
                        isActive
                          ? "border-accent bg-surface-muted text-primary"
                          : "border-border-subtle text-ink hover:bg-surface-muted",
                      )
                    }
                  >
                    <Icon className="h-5 w-5 shrink-0" aria-hidden="true" />
                    <span>{item.label}</span>
                  </NavLink>
                );
              })}
            </div>
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>

      <FixedEstop />
    </div>
  );
}
