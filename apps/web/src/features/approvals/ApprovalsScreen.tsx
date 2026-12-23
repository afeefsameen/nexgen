import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, X } from "lucide-react";
import { useState } from "react";
import { api, ApprovalItem, UserMe } from "../../api/client";
import { EmptyState, ErrorState, LoadingState } from "../../components/states/StandardStates";

export function ApprovalsScreen({ user }: { user: UserMe }) {
  const qc = useQueryClient();
  const [selected, setSelected] = useState<ApprovalItem | null>(null);
  const [reason, setReason] = useState("");
  const [actionError, setActionError] = useState<string | null>(null);

  const query = useQuery({
    queryKey: ["approvals", user.user_id],
    queryFn: api.listApprovals,
  });

  const decideMutation = useMutation({
    mutationFn: ({ id, decision, note }: { id: string; decision: "approved" | "rejected"; note: string }) =>
      api.decideApproval(id, decision, note),
    onSuccess: () => {
      setSelected(null);
      setReason("");
      setActionError(null);
      qc.invalidateQueries({ queryKey: ["approvals"] });
    },
    onError: (err) => {
      setActionError((err as Error).message);
    },
  });

  const isComplianceReadOnly = user.roles.includes("compliance_officer");

  return (
    <div className="space-y-4">
      <div>
        <h1 className="font-serif text-2xl font-semibold">Approvals Queue</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Dual-control workflow. Requesters cannot approve their own requests.
        </p>
      </div>

      {query.isLoading ? (
        <LoadingState label="Loading approvals..." />
      ) : query.isError ? (
        <ErrorState message={(query.error as Error).message} onRetry={() => query.refetch()} />
      ) : (query.data?.length ?? 0) === 0 ? (
        <EmptyState
          title="No Pending Approvals"
          description="There are no approval requests in your current scope."
        />
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-800/60">
              <tr>
                <th className="px-4 py-3">Workflow</th>
                <th className="px-4 py-3">Summary</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {query.data?.map((item) => {
                const isOwnRequest = item.requester_id === user.user_id;
                return (
                  <tr key={item.id}>
                    <td className="px-4 py-3 font-medium capitalize">{item.workflow_type}</td>
                    <td className="px-4 py-3 text-slate-600 dark:text-slate-300">
                      {String(item.payload_snapshot.summary ?? item.target_type)}
                    </td>
                    <td className="px-4 py-3">
                      <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium capitalize dark:bg-slate-800">
                        {item.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      {item.status === "pending" && !isComplianceReadOnly ? (
                        <button
                          type="button"
                          disabled={isOwnRequest}
                          title={isOwnRequest ? "Requesters cannot approve their own request" : "Review"}
                          onClick={() => setSelected(item)}
                          className="rounded-lg bg-[#14213D] px-3 py-1.5 text-xs font-medium text-white disabled:cursor-not-allowed disabled:opacity-40 dark:bg-[#0F6E6A]"
                        >
                          {isOwnRequest ? "Self-Approval Blocked" : "Review"}
                        </button>
                      ) : (
                        <span className="text-xs text-slate-400">—</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {selected && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Review approval request"
          className="fixed inset-0 z-50 flex justify-end bg-black/40"
        >
          <div className="h-full w-full max-w-md bg-white p-6 shadow-xl dark:bg-slate-900">
            <div className="flex items-center justify-between border-b border-slate-200 pb-3 dark:border-slate-800">
              <h2 className="font-serif text-lg font-semibold capitalize">
                Review {selected.workflow_type}
              </h2>
              <button type="button" onClick={() => setSelected(null)}>
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="mt-4 space-y-4">
              <label className="block text-xs font-medium">
                Decision Reason
                <textarea
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  rows={3}
                  className="mt-1 w-full rounded-lg border border-slate-300 p-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                />
              </label>

              {actionError && (
                <p role="alert" className="text-xs font-medium text-rose-700">
                  {actionError}
                </p>
              )}

              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={decideMutation.isPending}
                  onClick={() =>
                    decideMutation.mutate({ id: selected.id, decision: "approved", note: reason })
                  }
                  className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-[#0F6E6A] py-2 text-xs font-medium text-white"
                >
                  <Check className="h-3.5 w-3.5" /> Approve
                </button>
                <button
                  type="button"
                  disabled={decideMutation.isPending}
                  onClick={() =>
                    decideMutation.mutate({ id: selected.id, decision: "rejected", note: reason })
                  }
                  className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-rose-700 py-2 text-xs font-medium text-white"
                >
                  <X className="h-3.5 w-3.5" /> Reject
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
