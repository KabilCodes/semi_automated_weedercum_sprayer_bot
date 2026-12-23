import { type ReactNode } from "react";
import { Leaf } from "lucide-react";
import { ModeBanner } from "@/components/layout/ModeBanner";

export function AuthLayout({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle: string;
  children: ReactNode;
}) {
  return (
    <div className="flex min-h-screen w-full flex-col bg-canvas">
      <ModeBanner />
      <main className="flex flex-1 items-center justify-center px-4 py-8">
        <div className="w-full max-w-md rounded-2xl border border-border-subtle bg-surface p-6 shadow-sm sm:p-8">
          <div className="mb-6 flex items-center gap-3">
            <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-primary text-white">
              <Leaf className="h-6 w-6 text-accent" aria-hidden="true" />
            </span>
            <div>
              <p className="text-lg font-extrabold tracking-tight text-primary">AgriGuardian</p>
              <p className="text-xs font-medium text-ink-muted">
                Solar Weeder-cum-Sprayer Control System
              </p>
            </div>
          </div>

          <h1 className="text-xl font-bold text-ink">{title}</h1>
          <p className="mt-1 text-sm text-ink-muted">{subtitle}</p>

          <div className="mt-6">{children}</div>

          <p className="mt-6 border-t border-border-subtle pt-4 text-[11px] leading-relaxed text-ink-muted">
            Prototype notice: Not a certified safety-rated control system. Always keep physical
            emergency stop accessible when operating hardware.
          </p>
        </div>
      </main>
    </div>
  );
}
