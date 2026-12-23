import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";
import { api } from "../../api/client";
import { EmptyState, ErrorState, LoadingState } from "../../components/states/StandardStates";

export function JobsScreen() {
  const qc = useQueryClient();
  const query = useQuery({
    queryKey: ["jobs"],
    queryFn: api.listJobs,
  });

  const retryMutation = useMutation({
    mutationFn: (jobId: string) => api.retryJob(jobId),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["jobs"] }),
  });

  return (
    <div className="space-y-4">
      <div>
        <h1 className="font-serif text-2xl font-semibold">Background Jobs</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          SQLite-persisted APScheduler and background task status with retry support.
        </p>
      </div>

      {query.isLoading ? (
        <LoadingState label="Loading background jobs..." />
      ) : query.isError ? (
        <ErrorState message={(query.error as Error).message} onRetry={() => query.refetch()} />
      ) : (query.data?.length ?? 0) === 0 ? (
        <EmptyState title="No Background Jobs" description="No jobs have been queued yet." />
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-800/60">
              <tr>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Attempts</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {query.data?.map((j) => (
                <tr key={j.id}>
                  <td className="px-4 py-3 font-medium">{j.job_type}</td>
                  <td className="px-4 py-3 capitalize">{j.status}</td>
                  <td className="px-4 py-3 tabular-nums">{j.attempts}</td>
                  <td className="px-4 py-3 text-right">
                    {(j.status === "failed" || j.status === "interrupted") && (
                      <button
                        type="button"
                        onClick={() => retryMutation.mutate(j.id)}
                        className="inline-flex items-center gap-1 rounded-lg bg-[#14213D] px-2.5 py-1 text-xs text-white"
                      >
                        <RefreshCw className="h-3 w-3" /> Retry
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
