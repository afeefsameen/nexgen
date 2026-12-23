import { AlertTriangle, Clock, Inbox, Lock, RefreshCw } from "lucide-react";

export function LoadingState({ label = "Loading records..." }: { label?: string }) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="flex flex-col items-center justify-center rounded-xl border border-slate-200/80 bg-white p-10 text-center dark:border-slate-800 dark:bg-slate-900"
    >
      <div className="h-7 w-7 animate-spin rounded-full border-2 border-[#0F6E6A] border-t-transparent" />
      <p className="mt-3 text-sm text-slate-600 dark:text-slate-300">{label}</p>
    </div>
  );
}

export function EmptyState({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-white/70 p-10 text-center dark:border-slate-700 dark:bg-slate-900/60">
      <Inbox className="h-8 w-8 text-slate-400" />
      <h3 className="mt-3 font-serif text-lg font-semibold text-[#14213D] dark:text-white">
        {title}
      </h3>
      <p className="mt-1 max-w-md text-sm text-slate-600 dark:text-slate-400">{description}</p>
    </div>
  );
}

export function ErrorState({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div
      role="alert"
      className="flex flex-col items-center justify-center rounded-xl border border-rose-200 bg-rose-50/80 p-8 text-center dark:border-rose-900/60 dark:bg-rose-950/30"
    >
      <AlertTriangle className="h-7 w-7 text-rose-700 dark:text-rose-400" />
      <p className="mt-2 text-sm font-medium text-rose-900 dark:text-rose-200">{message}</p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-4 inline-flex items-center gap-1.5 rounded-lg bg-[#14213D] px-3.5 py-2 text-xs font-medium text-white hover:bg-[#1d2f56]"
        >
          <RefreshCw className="h-3.5 w-3.5" /> Retry
        </button>
      )}
    </div>
  );
}

export function StaleDataBanner({ asOf }: { asOf: string }) {
  return (
    <div className="flex items-center gap-2.5 rounded-lg border border-[#A8823A]/40 bg-[#A8823A]/10 px-4 py-2.5 text-xs text-[#14213D] dark:text-amber-200">
      <Clock className="h-4 w-4 shrink-0 text-[#A8823A]" />
      <span>
        Data may be delayed. Last verified provider update: <strong className="tabular-nums">{asOf}</strong>.
      </span>
    </div>
  );
}

export function NoPermissionState({
  resource = "this resource",
}: {
  resource?: string;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-slate-200 bg-white p-10 text-center dark:border-slate-800 dark:bg-slate-900">
      <Lock className="h-7 w-7 text-slate-400" />
      <h3 className="mt-3 font-serif text-lg font-semibold text-[#14213D] dark:text-white">
        Access Restricted
      </h3>
      <p className="mt-1 max-w-md text-sm text-slate-600 dark:text-slate-400">
        Your current role and household/plan permissions do not grant access to {resource}.
      </p>
    </div>
  );
}
