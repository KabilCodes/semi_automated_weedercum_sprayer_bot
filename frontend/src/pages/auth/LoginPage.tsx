import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { AlertCircle, FlaskConical, Loader2 } from "lucide-react";
import { apiRequest, ApiError } from "@/api/client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { AuthResponse } from "@/lib/types";
import { AuthLayout } from "@/pages/auth/AuthLayout";
import { useAuthStore } from "@/stores/authStore";
import { useSystemStore } from "@/stores/systemStore";

const loginSchema = z.object({
  email: z.string().email("Enter a valid email address."),
  password: z.string().min(1, "Password is required."),
});

type LoginFormValues = z.infer<typeof loginSchema>;

const DEMO_ACCOUNTS = [
  { role: "Admin", email: "admin@demo.local", desc: "Full access, settings, mode switch, users" },
  { role: "Operator", email: "operator@demo.local", desc: "Drive, spray, weeder, clearance, E-Stop" },
  { role: "Viewer", email: "viewer@demo.local", desc: "Read-only monitoring & reports" },
];

export function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const setSession = useAuthStore((s) => s.setSession);
  const operatingMode = useSystemStore((s) => s.health?.operating_mode);
  const [serverError, setServerError] = useState<string | null>(null);
  const successNotice = (location.state as { notice?: string } | null)?.notice ?? null;

  const {
    register,
    setValue,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
  });

  async function onSubmit(values: LoginFormValues) {
    setServerError(null);
    try {
      const auth = await apiRequest<AuthResponse>("/api/v1/auth/login", {
        method: "POST",
        body: JSON.stringify(values),
        skipAuth: true,
      });
      setSession(auth);
      navigate("/", { replace: true });
    } catch (err) {
      setServerError(
        err instanceof ApiError ? err.detail : "Unable to sign in. Please try again.",
      );
    }
  }

  return (
    <AuthLayout title="Sign in" subtitle="Access the AgriGuardian monitoring and control console.">
      {successNotice && (
        <div
          role="status"
          className="mb-4 rounded-lg border border-ok-border bg-ok-bg px-3.5 py-2.5 text-sm font-medium text-ok"
        >
          {successNotice}
        </div>
      )}

      {serverError && (
        <div
          role="alert"
          className="mb-4 flex items-start gap-2 rounded-lg border border-danger-border bg-danger-bg px-3.5 py-2.5 text-sm font-medium text-danger-dark"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{serverError}</span>
        </div>
      )}

      <form onSubmit={handleSubmit(onSubmit)} className="flex flex-col gap-4" noValidate>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="login-email">Email</Label>
          <Input
            id="login-email"
            type="email"
            autoComplete="email"
            placeholder="operator@demo.local"
            {...register("email")}
          />
          {errors.email && <p className="text-xs font-medium text-danger-dark">{errors.email.message}</p>}
        </div>

        <div className="flex flex-col gap-1.5">
          <div className="flex items-center justify-between gap-2">
            <Label htmlFor="login-password">Password</Label>
            <Link
              to="/forgot-password"
              className="text-xs font-semibold text-primary underline underline-offset-2 hover:text-accent-dark"
            >
              Forgot password?
            </Link>
          </div>
          <Input
            id="login-password"
            type="password"
            autoComplete="current-password"
            {...register("password")}
          />
          {errors.password && (
            <p className="text-xs font-medium text-danger-dark">{errors.password.message}</p>
          )}
        </div>

        <Button type="submit" disabled={isSubmitting} className="mt-1 w-full">
          {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
          <span>{isSubmitting ? "Signing in…" : "Sign in"}</span>
        </Button>
      </form>

      {/* Demo accounts panel shown ONLY when server reports DEMO MODE */}
      {operatingMode === "demo" && (
        <div className="mt-5 rounded-xl border border-warning-border bg-warning-bg p-3.5 text-warning">
          <div className="mb-2 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide">
            <FlaskConical className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Demo Mode Accounts (never created in real mode)</span>
          </div>
          <p className="mb-2.5 text-xs">
            Password for all demo accounts: <code className="rounded bg-white/80 px-1.5 py-0.5 font-mono font-bold text-ink">Demo@12345</code>
          </p>
          <div className="flex flex-col gap-1.5">
            {DEMO_ACCOUNTS.map((acct) => (
              <button
                key={acct.email}
                type="button"
                onClick={() => {
                  setValue("email", acct.email, { shouldValidate: true });
                  setValue("password", "Demo@12345", { shouldValidate: true });
                }}
                className="flex min-h-12 items-center justify-between gap-2 rounded-lg border border-warning-border/70 bg-white px-3 py-1.5 text-left text-xs text-ink hover:bg-surface-muted cursor-pointer"
              >
                <div className="min-w-0">
                  <p className="font-bold text-primary">
                    {acct.role} · <span className="font-mono font-medium">{acct.email}</span>
                  </p>
                  <p className="truncate text-[11px] text-ink-muted">{acct.desc}</p>
                </div>
                <span className="shrink-0 font-bold text-accent-dark">Fill</span>
              </button>
            ))}
          </div>
        </div>
      )}

      <p className="mt-5 text-center text-sm text-ink-muted">
        Need read-only access?{" "}
        <Link to="/register" className="font-semibold text-primary underline underline-offset-2">
          Create an account
        </Link>
      </p>
    </AuthLayout>
  );
}
