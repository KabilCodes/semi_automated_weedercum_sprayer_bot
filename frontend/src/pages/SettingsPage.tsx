import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  CheckCircle2,
  Cpu,
  History,
  Server,
  Shield,
  Users,
  Wifi,
} from "lucide-react";
import { apiRequest, ApiError, getApiBaseUrl, setApiBaseUrl } from "@/api/client";
import { StateBadge } from "@/components/status/StateBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { AuditLogView, UserAdminView, UserRole } from "@/lib/types";
import { formatLocalTime } from "@/lib/utils";
import { useAuthStore } from "@/stores/authStore";
import { useSystemStore } from "@/stores/systemStore";

export function SettingsPage() {
  const user = useAuthStore((s) => s.user);
  const health = useSystemStore((s) => s.health);
  const isAdmin = user?.role === "admin";
  const queryClient = useQueryClient();

  const [serverUrlInput, setServerUrlInput] = useState(getApiBaseUrl());
  const [serverUrlMsg, setServerUrlMsg] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState<{ tone: "ok" | "error"; text: string } | null>(null);

  const usersQuery = useQuery({
    queryKey: ["admin-users"],
    queryFn: () => apiRequest<UserAdminView[]>("/api/v1/users"),
    enabled: isAdmin,
  });

  const auditQuery = useQuery({
    queryKey: ["admin-audit-logs"],
    queryFn: () => apiRequest<AuditLogView[]>("/api/v1/users/audit-logs?limit=25"),
    enabled: isAdmin,
  });

  const roleMutation = useMutation({
    mutationFn: ({ userId, role }: { userId: string; role: UserRole }) =>
      apiRequest<UserAdminView>(`/api/v1/users/${userId}/role`, {
        method: "PATCH",
        body: JSON.stringify({ role }),
      }),
    onSuccess: (updated) => {
      setActionMsg({ tone: "ok", text: `Updated ${updated.email} role to ${updated.role}.` });
      queryClient.invalidateQueries({ queryKey: ["admin-users"] });
      queryClient.invalidateQueries({ queryKey: ["admin-audit-logs"] });
    },
    onError: (err) => {
      setActionMsg({
        tone: "error",
        text: err instanceof ApiError ? err.detail : "Could not update user role.",
      });
    },
  });

  const statusMutation = useMutation({
    mutationFn: ({ userId, is_active }: { userId: string; is_active: boolean }) =>
      apiRequest<UserAdminView>(`/api/v1/users/${userId}/status`, {
        method: "PATCH",
        body: JSON.stringify({ is_active }),
      }),
    onSuccess: (updated) => {
      setActionMsg({
        tone: "ok",
        text: `${updated.email} is now ${updated.is_active ? "active" : "deactivated"}.`,
      });
      queryClient.invalidateQueries({ queryKey: ["admin-users"] });
      queryClient.invalidateQueries({ queryKey: ["admin-audit-logs"] });
    },
    onError: (err) => {
      setActionMsg({
        tone: "error",
        text: err instanceof ApiError ? err.detail : "Could not update account status.",
      });
    },
  });

  function handleSaveServerUrl(e: React.FormEvent) {
    e.preventDefault();
    setApiBaseUrl(serverUrlInput);
    setServerUrlMsg(
      serverUrlInput.trim()
        ? `Saved server address (${serverUrlInput.trim()}). Reload the page to apply.`
        : "Reset to same-origin server proxy. Reload the page to apply.",
    );
  }

  const hwFlags = health?.hardware_profile;
  const featureRows = [
    { label: "GPS Module", enabled: hwFlags?.gps_enabled ?? false },
    { label: "Battery Management System (BMS)", enabled: hwFlags?.bms_enabled ?? false },
    { label: "Solar Current / Power Sensor", enabled: hwFlags?.solar_current_enabled ?? false },
    { label: "Pump Flow / Pressure Feedback", enabled: hwFlags?.pump_feedback_enabled ?? false },
    { label: "Weeder Motor Current Sensor", enabled: hwFlags?.weeder_current_enabled ?? false },
    { label: "Pump PWM Speed Control", enabled: hwFlags?.spray_pwm_enabled ?? false },
  ];

  return (
    <div className="flex flex-col gap-5">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-ink">Robot Settings</h1>
        <p className="mt-0.5 text-sm text-ink-muted">
          Operating mode, hardware profile flags, provisioning guidance, and access management.
        </p>
      </div>

      {/* Operating mode & Wi-Fi AP guidance */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader className="flex-row items-center gap-2 pb-2">
            <Cpu className="h-5 w-5 text-primary" aria-hidden="true" />
            <div>
              <CardTitle>Hardware Profile Flags</CardTitle>
              <CardDescription>Optional modules default OFF until fitted and verified.</CardDescription>
            </div>
          </CardHeader>
          <CardContent className="flex flex-col gap-2">
            {featureRows.map((row) => (
              <div
                key={row.label}
                className="flex items-center justify-between gap-2 rounded-lg border border-border-subtle px-3 py-2 text-sm"
              >
                <span className="font-medium text-ink">{row.label}</span>
                <StateBadge
                  tone={row.enabled ? "ok" : "offline"}
                  label={row.enabled ? "Enabled" : "Not fitted"}
                />
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-row items-center gap-2 pb-2">
            <Wifi className="h-5 w-5 text-primary" aria-hidden="true" />
            <div>
              <CardTitle>ESP32 Wi-Fi Provisioning</CardTitle>
              <CardDescription>AP setup portal guidance (passwords are never stored in this app).</CardDescription>
            </div>
          </CardHeader>
          <CardContent className="flex flex-col gap-3 text-sm text-ink">
            <ol className="list-decimal space-y-1.5 pl-5 text-ink-muted">
              <li>Confirm the physical E-Stop is engaged and wheels are raised before commissioning.</li>
              <li>Power the ESP32; if unconfigured, it starts a temporary local Wi-Fi setup access point.</li>
              <li>Connect directly to that access point from your phone to enter field Wi-Fi credentials on the ESP32 portal.</li>
              <li>Credentials live only on the ESP32 flash (and untracked <code>firmware/include/credentials.h</code>).</li>
            </ol>
            <div className="rounded-lg border border-border-subtle bg-surface-muted/60 px-3 py-2 text-xs font-medium text-ink">
              Security note: AgriGuardian never requests, displays, or stores your Wi-Fi password.
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Configurable server URL */}
      <Card>
        <CardHeader className="flex-row items-center gap-2 pb-2">
          <Server className="h-5 w-5 text-primary" aria-hidden="true" />
          <div>
            <CardTitle>Server Connection Address</CardTitle>
            <CardDescription>
              Leave blank when using the web app&apos;s own origin. Set the LAN URL for Android / remote PWA use.
            </CardDescription>
          </div>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSaveServerUrl} className="flex flex-col gap-3 sm:flex-row sm:items-end">
            <div className="flex flex-1 flex-col gap-1.5">
              <Label htmlFor="server-url">Backend base URL</Label>
              <Input
                id="server-url"
                placeholder="https://192.168.1.50:8000"
                value={serverUrlInput}
                onChange={(e) => setServerUrlInput(e.target.value)}
              />
            </div>
            <Button type="submit" variant="secondary">
              Save address
            </Button>
          </form>
          {serverUrlMsg && (
            <p className="mt-2 text-xs font-medium text-ok">{serverUrlMsg}</p>
          )}
        </CardContent>
      </Card>

      {/* Admin User Management */}
      <Card>
        <CardHeader className="flex-row items-center gap-2 pb-2">
          <Users className="h-5 w-5 text-primary" aria-hidden="true" />
          <div>
            <CardTitle>User Management</CardTitle>
            <CardDescription>
              {isAdmin
                ? "Assign roles (Admin, Operator, Viewer) and activate or deactivate accounts."
                : "Administrator privileges are required to manage users."}
            </CardDescription>
          </div>
        </CardHeader>
        <CardContent>
          {!isAdmin ? (
            <div className="flex items-center gap-2 rounded-lg border border-border-subtle bg-surface-muted/50 p-4 text-sm text-ink-muted">
              <Shield className="h-5 w-5 shrink-0 text-primary" aria-hidden="true" />
              <span>Your current role is <strong className="text-ink">{user?.role}</strong>. Contact an Admin for role changes.</span>
            </div>
          ) : (
            <div className="flex flex-col gap-3">
              {actionMsg && (
                <div
                  role={actionMsg.tone === "error" ? "alert" : "status"}
                  className={`flex items-start gap-2 rounded-lg border px-3.5 py-2.5 text-sm font-medium ${
                    actionMsg.tone === "ok"
                      ? "border-ok-border bg-ok-bg text-ok"
                      : "border-danger-border bg-danger-bg text-danger-dark"
                  }`}
                >
                  {actionMsg.tone === "ok" ? (
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  ) : (
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  )}
                  <span>{actionMsg.text}</span>
                </div>
              )}

              {usersQuery.isLoading && <p className="text-sm text-ink-muted">Loading accounts…</p>}
              {usersQuery.isError && (
                <p className="text-sm font-medium text-danger-dark">Failed to load user accounts.</p>
              )}

              {usersQuery.data && (
                <div className="flex flex-col gap-2.5">
                  {usersQuery.data.map((acct) => (
                    <div
                      key={acct.id}
                      className="flex flex-col gap-3 rounded-xl border border-border-subtle bg-surface-muted/35 p-3.5 sm:flex-row sm:items-center sm:justify-between"
                    >
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <p className="truncate text-sm font-bold text-ink">{acct.full_name}</p>
                          <StateBadge
                            tone={acct.is_active ? "ok" : "danger"}
                            label={acct.is_active ? "Active" : "Inactive"}
                          />
                        </div>
                        <p className="truncate text-xs text-ink-muted">{acct.email}</p>
                        <p className="text-[11px] text-ink-muted">
                          Joined {formatLocalTime(acct.created_at)}
                        </p>
                      </div>

                      <div className="flex flex-wrap items-center gap-2">
                        <label className="sr-only" htmlFor={`role-${acct.id}`}>
                          Role for {acct.email}
                        </label>
                        <select
                          id={`role-${acct.id}`}
                          value={acct.role}
                          disabled={roleMutation.isPending}
                          onChange={(e) =>
                            roleMutation.mutate({
                              userId: acct.id,
                              role: e.target.value as UserRole,
                            })
                          }
                          className="min-h-12 rounded-lg border border-border-subtle bg-surface px-3 text-sm font-semibold text-ink cursor-pointer"
                        >
                          <option value="admin">Admin</option>
                          <option value="operator">Operator</option>
                          <option value="viewer">Viewer</option>
                        </select>

                        <Button
                          variant={acct.is_active ? "secondary" : "accent"}
                          size="sm"
                          disabled={statusMutation.isPending || acct.id === user?.id}
                          onClick={() =>
                            statusMutation.mutate({
                              userId: acct.id,
                              is_active: !acct.is_active,
                            })
                          }
                        >
                          {acct.is_active ? "Deactivate" : "Activate"}
                        </Button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Admin Audit Log */}
      {isAdmin && (
        <Card>
          <CardHeader className="flex-row items-center gap-2 pb-2">
            <History className="h-5 w-5 text-primary" aria-hidden="true" />
            <div>
              <CardTitle>Recent Security &amp; Control Audit Log</CardTitle>
              <CardDescription>Immutable UTC timestamps displayed in your local time zone.</CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            {auditQuery.isLoading && <p className="text-sm text-ink-muted">Loading audit logs…</p>}
            {auditQuery.data && auditQuery.data.length === 0 && (
              <p className="text-sm text-ink-muted">No audit events recorded yet.</p>
            )}
            {auditQuery.data && auditQuery.data.length > 0 && (
              <div className="flex flex-col gap-2">
                {auditQuery.data.map((entry) => (
                  <div
                    key={entry.id}
                    className="flex flex-col gap-1 rounded-lg border border-border-subtle px-3 py-2 text-xs sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="min-w-0">
                      <span className="font-mono font-semibold text-primary">{entry.action}</span>
                      <span className="mx-2 text-ink-muted">·</span>
                      <span className="font-semibold text-ink">{entry.result}</span>
                      {entry.reason && (
                        <p className="truncate text-ink-muted">{entry.reason}</p>
                      )}
                    </div>
                    <span className="shrink-0 tabular-nums text-ink-muted">
                      {formatLocalTime(entry.created_at)}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
