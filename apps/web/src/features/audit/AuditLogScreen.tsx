import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../api/client";
import { EmptyState, ErrorState, LoadingState } from "../../components/states/StandardStates";

export function AuditLogScreen() {
  const [filter, setFilter] = useState("");
  const query = useQuery({
    queryKey: ["audit-events"],
    queryFn: api.listAuditEvents,
  });

  const filtered = (query.data ?? []).filter((e) =>
    e.action.toLowerCase().includes(filter.trim().toLowerCase()),
  );

  return (
    <div className="space-y-4">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h1 className="font-serif text-2xl font-semibold">Audit Trail</h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Immutable, append-only record of all state changes.
          </p>
        </div>
        <input
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          placeholder="Filter by action..."
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800"
        />
      </div>

      {query.isLoading ? (
        <LoadingState label="Loading audit trail..." />
      ) : query.isError ? (
        <ErrorState message={(query.error as Error).message} onRetry={() => query.refetch()} />
      ) : filtered.length === 0 ? (
        <EmptyState title="No Audit Events" description="No matching events in your scope." />
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-800/60">
              <tr>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Target</th>
                <th className="px-4 py-3">Actor Role</th>
                <th className="px-4 py-3">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {filtered.map((ev) => (
                <tr key={ev.id}>
                  <td className="px-4 py-3 font-mono text-xs">{ev.action}</td>
                  <td className="px-4 py-3 text-slate-600 dark:text-slate-300">{ev.target_type}</td>
                  <td className="px-4 py-3 text-xs">{ev.actor_role}</td>
                  <td className="px-4 py-3 text-xs tabular-nums text-slate-500">
                    {new Date(ev.created_at).toLocaleString()}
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
