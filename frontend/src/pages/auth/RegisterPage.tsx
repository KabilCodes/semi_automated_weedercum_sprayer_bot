import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router-dom";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { AlertCircle, Info, Loader2 } from "lucide-react";
import { apiRequest, ApiError } from "@/api/client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { AuthLayout } from "@/pages/auth/AuthLayout";

const registerSchema = z
  .object({
    full_name: z.string().min(2, "Full name must be at least 2 characters.").max(120),
    email: z.string().email("Enter a valid email address."),
    password: z.string().min(10, "Password must be at least 10 characters.").max(128),
    confirm_password: z.string(),
  })
  .refine((data) => data.password === data.confirm_password, {
    message: "Passwords do not match.",
    path: ["confirm_password"],
  });

type RegisterFormValues = z.infer<typeof registerSchema>;

export function RegisterPage() {
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterFormValues>({
    resolver: zodResolver(registerSchema),
  });

  async function onSubmit(values: RegisterFormValues) {
    setServerError(null);
    try {
      await apiRequest("/api/v1/auth/register", {
        method: "POST",
        skipAuth: true,
        body: JSON.stringify({
          full_name: values.full_name,
          email: values.email,
          password: values.password,
        }),
      });
      navigate("/login", {
        replace: true,
        state: { notice: "Account created with Viewer (read-only) access. Please sign in." },
      });
    } catch (err) {
      setServerError(
        err instanceof ApiError ? err.detail : "Registration failed. Please try again.",
      );
    }
  }

  return (
    <AuthLayout
      title="Create account"
      subtitle="Public registration grants Viewer (read-only) access."
    >
      <div className="mb-4 flex items-start gap-2 rounded-lg border border-border-subtle bg-surface-muted px-3.5 py-2.5 text-xs font-medium text-ink">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
        <span>An administrator must promote your account to Operator or Admin before you can control the robot.</span>
      </div>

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
          <Label htmlFor="reg-name">Full name</Label>
          <Input id="reg-name" autoComplete="name" {...register("full_name")} />
          {errors.full_name && (
            <p className="text-xs font-medium text-danger-dark">{errors.full_name.message}</p>
          )}
        </div>

        <div className="flex flex-col gap-1.5">
          <Label htmlFor="reg-email">Email</Label>
          <Input id="reg-email" type="email" autoComplete="email" {...register("email")} />
          {errors.email && (
            <p className="text-xs font-medium text-danger-dark">{errors.email.message}</p>
          )}
        </div>

        <div className="flex flex-col gap-1.5">
          <Label htmlFor="reg-password">Password (min 10 characters)</Label>
          <Input
            id="reg-password"
            type="password"
            autoComplete="new-password"
            {...register("password")}
          />
          {errors.password && (
            <p className="text-xs font-medium text-danger-dark">{errors.password.message}</p>
          )}
        </div>

        <div className="flex flex-col gap-1.5">
          <Label htmlFor="reg-confirm">Confirm password</Label>
          <Input
            id="reg-confirm"
            type="password"
            autoComplete="new-password"
            {...register("confirm_password")}
          />
          {errors.confirm_password && (
            <p className="text-xs font-medium text-danger-dark">{errors.confirm_password.message}</p>
          )}
        </div>

        <Button type="submit" disabled={isSubmitting} className="mt-1 w-full">
          {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
          <span>{isSubmitting ? "Creating account…" : "Create Viewer account"}</span>
        </Button>
      </form>

      <p className="mt-5 text-center text-sm text-ink-muted">
        Already have an account?{" "}
        <Link to="/login" className="font-semibold text-primary underline underline-offset-2">
          Sign in
        </Link>
      </p>
    </AuthLayout>
  );
}
