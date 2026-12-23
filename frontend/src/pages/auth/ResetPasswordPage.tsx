import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { AlertCircle, Loader2 } from "lucide-react";
import { apiRequest, ApiError } from "@/api/client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { AuthLayout } from "@/pages/auth/AuthLayout";

const resetSchema = z
  .object({
    token: z.string().min(20, "Enter the full reset token."),
    new_password: z.string().min(10, "Password must be at least 10 characters.").max(128),
    confirm_password: z.string(),
  })
  .refine((data) => data.new_password === data.confirm_password, {
    message: "Passwords do not match.",
    path: ["confirm_password"],
  });

type ResetValues = z.infer<typeof resetSchema>;

export function ResetPasswordPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ResetValues>({
    resolver: zodResolver(resetSchema),
    defaultValues: { token: params.get("token") ?? "" },
  });

  async function onSubmit(values: ResetValues) {
    setServerError(null);
    try {
      await apiRequest("/api/v1/auth/reset-password", {
        method: "POST",
        skipAuth: true,
        body: JSON.stringify({
          token: values.token.trim(),
          new_password: values.new_password,
        }),
      });
      navigate("/login", {
        replace: true,
        state: { notice: "Password reset complete. Sign in with your new password." },
      });
    } catch (err) {
      setServerError(
        err instanceof ApiError ? err.detail : "Reset failed. The token may have expired.",
      );
    }
  }

  return (
    <AuthLayout
      title="Set a new password"
      subtitle="Single-use reset tokens invalidate all existing sessions."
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

      <form onSubmit={handleSubmit(onSubmit)} className="flex flex-col gap-4" noValidate>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="reset-token">Reset token</Label>
          <Input id="reset-token" autoComplete="off" {...register("token")} />
          {errors.token && (
            <p className="text-xs font-medium text-danger-dark">{errors.token.message}</p>
          )}
        </div>

        <div className="flex flex-col gap-1.5">
          <Label htmlFor="reset-new-password">New password (min 10 characters)</Label>
          <Input
            id="reset-new-password"
            type="password"
            autoComplete="new-password"
            {...register("new_password")}
          />
          {errors.new_password && (
            <p className="text-xs font-medium text-danger-dark">{errors.new_password.message}</p>
          )}
        </div>

        <div className="flex flex-col gap-1.5">
          <Label htmlFor="reset-confirm">Confirm new password</Label>
          <Input
            id="reset-confirm"
            type="password"
            autoComplete="new-password"
            {...register("confirm_password")}
          />
          {errors.confirm_password && (
            <p className="text-xs font-medium text-danger-dark">{errors.confirm_password.message}</p>
          )}
        </div>

        <Button type="submit" disabled={isSubmitting} className="w-full">
          {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
          <span>{isSubmitting ? "Updating password…" : "Update password"}</span>
        </Button>
      </form>

      <p className="mt-5 text-center text-sm text-ink-muted">
        <Link to="/login" className="font-semibold text-primary underline underline-offset-2">
          Back to sign in
        </Link>
      </p>
    </AuthLayout>
  );
}
