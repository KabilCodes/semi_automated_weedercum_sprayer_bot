import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link } from "react-router-dom";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { AlertCircle, AlertTriangle, CheckCircle2, Loader2 } from "lucide-react";
import { apiRequest, ApiError } from "@/api/client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { ForgotPasswordResponse } from "@/lib/types";
import { AuthLayout } from "@/pages/auth/AuthLayout";

const forgotSchema = z.object({
  email: z.string().email("Enter a valid email address."),
});

type ForgotValues = z.infer<typeof forgotSchema>;

export function ForgotPasswordPage() {
  const [serverError, setServerError] = useState<string | null>(null);
  const [result, setResult] = useState<ForgotPasswordResponse | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ForgotValues>({
    resolver: zodResolver(forgotSchema),
  });

  async function onSubmit(values: ForgotValues) {
    setServerError(null);
    setResult(null);
    try {
      const res = await apiRequest<ForgotPasswordResponse>("/api/v1/auth/forgot-password", {
        method: "POST",
        skipAuth: true,
        body: JSON.stringify(values),
      });
      setResult(res);
    } catch (err) {
      setServerError(
        err instanceof ApiError ? err.detail : "Could not process request. Please try again.",
      );
    }
  }

  return (
    <AuthLayout
      title="Reset password"
      subtitle="Request a single-use expiring password reset link."
    >
      {serverError && (
        <div
          role="alert"
          className="mb-4 flex items-start gap-2 rounded-lg border border-danger-border bg-danger-bg px-3.5 py-2.5 text-sm font-medium text-danger-dark"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{serverError}</span>
        </div>
      )}

      {result && (
        <div
          role="status"
          className={`mb-4 flex items-start gap-2 rounded-lg border px-3.5 py-3 text-sm font-medium ${
            result.dev_console_delivery
              ? "border-warning-border bg-warning-bg text-warning"
              : "border-ok-border bg-ok-bg text-ok"
          }`}
        >
          {result.dev_console_delivery ? (
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          ) : (
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          )}
          <span>{result.message}</span>
        </div>
      )}

      <form onSubmit={handleSubmit(onSubmit)} className="flex flex-col gap-4" noValidate>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="forgot-email">Account email</Label>
          <Input id="forgot-email" type="email" autoComplete="email" {...register("email")} />
          {errors.email && (
            <p className="text-xs font-medium text-danger-dark">{errors.email.message}</p>
          )}
        </div>

        <Button type="submit" disabled={isSubmitting} className="w-full">
          {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
          <span>{isSubmitting ? "Sending request…" : "Send reset link"}</span>
        </Button>
      </form>

      <div className="mt-5 flex items-center justify-between text-sm">
        <Link to="/login" className="font-semibold text-primary underline underline-offset-2">
          Back to sign in
        </Link>
        <Link to="/reset-password" className="font-medium text-ink-muted underline underline-offset-2">
          Have a token?
        </Link>
      </div>
    </AuthLayout>
  );
}
