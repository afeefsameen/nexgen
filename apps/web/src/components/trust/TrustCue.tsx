import { Info, X } from "lucide-react";
import { useState } from "react";

export function TrustCue({
  asOf,
  source,
  methodVersion = "Phase 0B Baseline",
}: {
  asOf: string;
  source: string;
  methodVersion?: string;
}) {
  const [open, setOpen] = useState(false);

  return (
    <>
      <div className="inline-flex flex-wrap items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
        <span className="tabular-nums">As of {asOf}</span>
        <span>•</span>
        <span>Source: {source}</span>
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="inline-flex items-center gap-1 font-medium text-[#0F6E6A] underline-offset-2 hover:underline dark:text-teal-400"
        >
          <Info className="h-3.5 w-3.5" />
          How was this calculated?
        </button>
      </div>

      {open && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Calculation disclosure"
          className="fixed inset-0 z-50 flex justify-end bg-black/40"
        >
          <div className="h-full w-full max-w-md bg-white p-6 shadow-xl dark:bg-slate-900">
            <div className="flex items-center justify-between border-b border-slate-200 pb-3 dark:border-slate-800">
              <h2 className="font-serif text-lg font-semibold text-[#14213D] dark:text-white">
                Calculation Disclosure
              </h2>
              <button
                type="button"
                aria-label="Close disclosure"
                onClick={() => setOpen(false)}
                className="rounded-md p-1 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <dl className="mt-4 space-y-3 text-sm">
              <div>
                <dt className="text-xs uppercase tracking-wider text-slate-500">As-Of Time</dt>
                <dd className="mt-0.5 font-medium tabular-nums">{asOf}</dd>
              </div>
              <div>
                <dt className="text-xs uppercase tracking-wider text-slate-500">Source</dt>
                <dd className="mt-0.5 font-medium">{source}</dd>
              </div>
              <div>
                <dt className="text-xs uppercase tracking-wider text-slate-500">Method & Version</dt>
                <dd className="mt-0.5 font-medium">{methodVersion}</dd>
              </div>
              <div>
                <dt className="text-xs uppercase tracking-wider text-slate-500">Limitations</dt>
                <dd className="mt-0.5 text-slate-600 dark:text-slate-300">
                  Local development build using test data. Portfolio valuations and net-worth
                  timeline figures are introduced in Phase 1.
                </dd>
              </div>
            </dl>
          </div>
        </div>
      )}
    </>
  );
}
