import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, X } from "lucide-react";
import { useState } from "react";
import { AccountItem, api, ApprovalItem, formatUSD, HoldingItem, UserMe } from "../../api/client";
import { EmptyState, LoadingState } from "../../components/states/StandardStates";

const ALLOCATION_SLICES = [
  { label: "Equity", pct: 54, color: "#5B4CE6" },
  { label: "Fixed income", pct: 28, color: "#10B981" },
  { label: "Alternatives", pct: 12, color: "#F59E0B" },
  { label: "Cash", pct: 6, color: "#EC4899" },
];

const DOT_COLORS = ["#5B4CE6", "#10B981", "#F59E0B", "#EC4899", "#3B82F6"];

const UPCOMING_ITEMS = [
  { label: "Required minimum distribution", value: "31 Dec" },
  { label: "Advisor video meeting", value: "8 Jan" },
  { label: "Estate plan review", value: "15 Feb" },
];

export function DashboardHome({
  user,
  onNavigate,
}: {
  user: UserMe;
  onNavigate?: (route: "approvals" | "tax" | "documents") => void;
}) {
  const qc = useQueryClient();
  const [selectedIdx, setSelectedIdx] = useState(5);
  const [selectedAccount, setSelectedAccount] = useState<AccountItem | null>(null);
  const [selectedHolding, setSelectedHolding] = useState<HoldingItem | null>(null);
  const [selectedApproval, setSelectedApproval] = useState<ApprovalItem | null>(null);
  const [reason, setReason] = useState("");
  const [decisionError, setDecisionError] = useState<string | null>(null);

  const householdsQuery = useQuery({ queryKey: ["households", user.user_id], queryFn: api.listHouseholds });
  const timelineQuery = useQuery({ queryKey: ["net-worth-timeline", user.user_id], queryFn: api.getNetWorthTimeline });
  const accountsQuery = useQuery({ queryKey: ["accounts", user.user_id], queryFn: api.listAccounts });
  const goalsQuery = useQuery({ queryKey: ["goals", user.user_id], queryFn: api.listGoals });
  const approvalsQuery = useQuery({ queryKey: ["approvals", user.user_id], queryFn: api.listApprovals });
  const taxQuery = useQuery({ queryKey: ["tax-summary"], queryFn: api.getTaxSummary });

  const holdingsQuery = useQuery({
    queryKey: ["holdings", selectedAccount?.id],
    queryFn: () => api.listHoldings(selectedAccount!.id),
    enabled: selectedAccount !== null,
  });

  const lotsQuery = useQuery({
    queryKey: ["tax-lots", selectedHolding?.id],
    queryFn: () => api.listTaxLots(selectedHolding!.id),
    enabled: selectedHolding !== null,
  });

  const decideMut = useMutation({
    mutationFn: ({ id, decision, note }: { id: string; decision: "approved" | "rejected"; note: string }) =>
      api.decideApproval(id, decision, note),
    onSuccess: () => {
      setSelectedApproval(null);
      setReason("");
      setDecisionError(null);
      qc.invalidateQueries({ queryKey: ["approvals"] });
    },
    onError: (err) => setDecisionError((err as Error).message),
  });

  const householdName = householdsQuery.data?.[0]?.name ?? `${user.full_name} household`;
  const points = timelineQuery.data ?? [];
  const safeIdx = Math.min(selectedIdx, Math.max(points.length - 1, 0));
  const activePoint = points[safeIdx];
  const latestNw = activePoint?.net_worth ?? "1205150";

  const firstGoal = goalsQuery.data?.[0];
  const fundedPct = firstGoal
    ? Math.min(
        100,
        Math.round((Number(firstGoal.funded_amount) / Math.max(Number(firstGoal.target_amount), 1)) * 100),
      )
    : 65;

  const tlhAmount =
    taxQuery.data?.tlh_opportunities.reduce(
      (acc, op) => acc + Math.abs(Number(op.unrealized_loss)),
      0,
    ) ?? 10000;

  const pendingApprovals = (approvalsQuery.data ?? []).filter((a) => a.status === "pending");

  // Net-worth chart geometry
  const values = points.map((p) => Number(p.net_worth));
  const minVal = values.length ? Math.min(...values) * 0.94 : 0;
  const maxVal = values.length ? Math.max(...values) * 1.02 : 1;
  const span = Math.max(maxVal - minVal, 1);
  const coords = points.map((p, i) => {
    const x = points.length <= 1 ? 220 : (i / (points.length - 1)) * 420 + 10;
    const y = 110 - ((Number(p.net_worth) - minVal) / span) * 90;
    return { x, y, p };
  });
  const linePts = coords.map((c) => `${c.x},${c.y}`).join(" ");
  const areaPts =
    coords.length > 0
      ? `M ${coords[0].x},120 L ${coords.map((c) => `${c.x},${c.y}`).join(" L ")} L ${coords[coords.length - 1].x},120 Z`
      : "";

  // Donut chart geometry (circumference = 2 * pi * 42 ≈ 263.89)
  const radius = 42;
  const circ = 2 * Math.PI * radius;
  let cumulative = 0;

  return (
    <div className="space-y-5">
      <div className="-mt-2">
        <h1 className="text-2xl font-semibold tracking-tight text-[#111827] dark:text-white">
          {householdName}
        </h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Sample data as of 22 Dec 2026, 4:00 pm ET. One custodian feed is delayed.
        </p>
      </div>

      {/* Row 1: Deep Indigo Net-Worth Card + Asset Allocation Donut */}
      <div className="animate-section grid gap-5 lg:grid-cols-12">
        <section className="flex flex-col justify-between rounded-2xl bg-gradient-to-br from-[#1C175C] to-[#120F40] p-6 text-white shadow-sm lg:col-span-7">
          <div>
            <p className="text-sm text-indigo-200/80">Total net worth</p>
            <p className="mt-1 text-4xl font-semibold tracking-tight tabular-nums">
              {formatUSD(latestNw)}
            </p>
            <p className="mt-1.5 text-sm font-medium text-[#5EEAD4] tabular-nums">
              +1.8% this month
            </p>
          </div>

          <div className="mt-6">
            {points.length > 0 ? (
              <svg viewBox="0 0 440 125" className="h-32 w-full overflow-visible" role="img" aria-label="Net worth chart">
                <defs>
                  <linearGradient id="indigo-mint-area" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#5EEAD4" stopOpacity="0.28" />
                    <stop offset="100%" stopColor="#5EEAD4" stopOpacity="0.02" />
                  </linearGradient>
                </defs>
                <path d={areaPts} fill="url(#indigo-mint-area)" />
                <polyline
                  fill="none"
                  stroke="#5EEAD4"
                  strokeWidth="2.5"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  points={linePts}
                />
                {coords.map((c, idx) => (
                  <circle
                    key={c.p.as_of_date}
                    cx={c.x}
                    cy={c.y}
                    r={idx === safeIdx ? 5 : 3}
                    fill={idx === safeIdx ? "#FFFFFF" : "#5EEAD4"}
                    className="cursor-pointer"
                    onClick={() => setSelectedIdx(idx)}
                  />
                ))}
              </svg>
            ) : (
              <div className="h-32" />
            )}
          </div>
        </section>

        <section className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-2xs lg:col-span-5 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-base font-semibold text-[#111827] dark:text-white">
            Asset allocation
          </h2>
          <div className="my-4 flex justify-center">
            <svg viewBox="0 0 120 120" className="h-36 w-36 -rotate-90" role="img" aria-label="Asset allocation donut">
              {ALLOCATION_SLICES.map((s) => {
                const dash = (s.pct / 100) * circ;
                const offset = -cumulative;
                cumulative += dash;
                return (
                  <circle
                    key={s.label}
                    cx="60"
                    cy="60"
                    r={radius}
                    fill="transparent"
                    stroke={s.color}
                    strokeWidth="16"
                    strokeDasharray={`${dash} ${circ - dash}`}
                    strokeDashoffset={offset}
                  />
                );
              })}
            </svg>
          </div>
          <div className="space-y-2 text-sm">
            {ALLOCATION_SLICES.map((s) => (
              <div key={s.label} className="flex items-center justify-between">
                <span className="flex items-center gap-2 text-slate-700 dark:text-slate-300">
                  <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: s.color }} />
                  {s.label}
                </span>
                <span className="font-medium tabular-nums">{s.pct}%</span>
              </div>
            ))}
          </div>
          <div className="mt-4 rounded-xl bg-rose-50 px-3.5 py-2 text-xs font-medium text-rose-800 dark:bg-rose-950/40 dark:text-rose-200">
            One stock is 14% of holdings
          </div>
        </section>
      </div>

      {/* Row 2: 3 Pastel KPI Cards */}
      <div className="animate-section animate-delay-1 grid gap-4 sm:grid-cols-3">
        <div className="rounded-2xl bg-[#E3F5EC] p-5 dark:bg-emerald-950/40">
          <p className="text-xs font-medium text-emerald-900/80 dark:text-emerald-200">
            Year-to-date return
          </p>
          <p className="mt-1.5 text-3xl font-semibold tabular-nums text-[#047857] dark:text-emerald-300">
            +9.4%
          </p>
          <p className="mt-1 text-xs text-emerald-900/70 tabular-nums dark:text-emerald-300/80">
            Benchmark +8.7%
          </p>
        </div>

        <button
          type="button"
          onClick={() => onNavigate?.("tax")}
          className="rounded-2xl bg-[#FEF0D7] p-5 text-left transition hover:brightness-98 dark:bg-amber-950/40"
        >
          <p className="text-xs font-medium text-amber-900/80 dark:text-amber-200">
            Harvestable tax loss
          </p>
          <p className="mt-1.5 text-3xl font-semibold tabular-nums text-[#92400E] dark:text-amber-300">
            {formatUSD(tlhAmount)}
          </p>
          <p className="mt-1 text-xs text-amber-900/70 dark:text-amber-300/80">
            1 wash-sale clear
          </p>
        </button>

        <div className="rounded-2xl bg-[#EAE8FE] p-5 dark:bg-indigo-950/40">
          <p className="text-xs font-medium text-indigo-950/80 dark:text-indigo-200">
            Retirement goal
          </p>
          <p className="mt-1.5 text-3xl font-semibold tabular-nums text-[#4338CA] dark:text-indigo-300">
            {fundedPct}% funded
          </p>
          <p className="mt-1 text-xs text-indigo-950/70 dark:text-indigo-300/80">
            On track for 2038
          </p>
        </div>
      </div>

      {/* Row 3: Accounts, Needs your approval, Upcoming */}
      <div className="animate-section animate-delay-2 grid gap-5 lg:grid-cols-3">
        <section className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-base font-semibold">Accounts</h2>
          {accountsQuery.isLoading ? (
            <div className="mt-3">
              <LoadingState label="Loading..." />
            </div>
          ) : (
            <div className="mt-3 space-y-2.5">
              {accountsQuery.data?.map((acct, idx) => (
                <button
                  key={acct.id}
                  type="button"
                  onClick={() => {
                    setSelectedAccount(acct);
                    setSelectedHolding(null);
                  }}
                  className="flex w-full items-center justify-between rounded-lg py-1.5 text-left text-sm hover:bg-slate-50 dark:hover:bg-slate-800/50"
                >
                  <span className="flex items-center gap-2.5 truncate text-slate-700 dark:text-slate-200">
                    <span
                      className="h-2.5 w-2.5 shrink-0 rounded-full"
                      style={{ backgroundColor: DOT_COLORS[idx % DOT_COLORS.length] }}
                    />
                    <span className="truncate">{acct.name}</span>
                  </span>
                  <span className="font-semibold tabular-nums">{formatUSD(acct.market_value)}</span>
                </button>
              ))}
            </div>
          )}
        </section>

        <section className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-base font-semibold">Needs your approval</h2>
          <div className="mt-3 space-y-2.5">
            {pendingApprovals.length > 0 ? (
              pendingApprovals.map((item) => {
                const isOwn = item.requester_id === user.user_id;
                return (
                  <div key={item.id} className="flex items-center justify-between gap-2 py-1 text-sm">
                    <span className="flex items-center gap-2.5 truncate text-slate-700 dark:text-slate-200">
                      <span className="h-2.5 w-2.5 shrink-0 rounded-full bg-[#F59E0B]" />
                      <span className="truncate">
                        {String(item.payload_snapshot.summary ?? item.workflow_type)}
                      </span>
                    </span>
                    <button
                      type="button"
                      disabled={isOwn}
                      onClick={() => setSelectedApproval(item)}
                      className="shrink-0 rounded-full bg-[#F0EEFF] px-3 py-1 text-xs font-medium text-[#4338CA] hover:bg-[#e3e0fd] disabled:opacity-40 dark:bg-indigo-950 dark:text-indigo-200"
                    >
                      {isOwn ? "Pending" : "Review"}
                    </button>
                  </div>
                );
              })
            ) : (
              <p className="py-2 text-sm text-slate-500">All approvals are up to date.</p>
            )}
          </div>
        </section>

        <section className="flex flex-col justify-between rounded-2xl border border-slate-200/80 bg-white p-5 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
          <div>
            <h2 className="text-base font-semibold">Upcoming</h2>
            <div className="mt-3 space-y-2.5">
              {UPCOMING_ITEMS.map((item) => (
                <div key={item.label} className="flex items-center justify-between gap-2 py-1 text-sm">
                  <span className="flex items-center gap-2.5 text-slate-700 dark:text-slate-200">
                    <span className="h-2.5 w-2.5 shrink-0 rounded-full bg-[#5B4CE6]" />
                    <span>{item.label}</span>
                  </span>
                  <span className="shrink-0 font-semibold tabular-nums">{item.value}</span>
                </div>
              ))}
            </div>
          </div>
          <div className="mt-4 rounded-xl bg-[#E3F5EC] px-3.5 py-2 text-xs font-medium text-[#065F46] dark:bg-emerald-950/50 dark:text-emerald-300">
            Scenarios advisor reviewed
          </div>
        </section>
      </div>

      {/* Account -> Holding -> Tax Lot Drill-Down Drawer */}
      {selectedAccount && (
        <div role="dialog" aria-modal="true" aria-label="Account drill-down" className="fixed inset-0 z-50 flex justify-end bg-black/40 backdrop-blur-[1px]">
          <div className="animate-drawer h-full w-full max-w-lg overflow-y-auto bg-white p-6 shadow-xl dark:bg-slate-900">
            <div className="flex items-center justify-between border-b border-slate-200 pb-3 dark:border-slate-800">
              <div>
                <p className="text-xs uppercase text-slate-500">
                  {selectedAccount.account_type} • {selectedAccount.account_mask}
                </p>
                <h2 className="text-lg font-semibold">{selectedAccount.name}</h2>
              </div>
              <button type="button" aria-label="Close drill-down" onClick={() => setSelectedAccount(null)}>
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="mt-4 space-y-4">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">Holdings</h3>
              {holdingsQuery.isLoading ? (
                <LoadingState label="Loading holdings..." />
              ) : (holdingsQuery.data?.length ?? 0) === 0 ? (
                <EmptyState title="No Holdings" description="Cash or liability account." />
              ) : (
                <div className="divide-y divide-slate-200 dark:divide-slate-800">
                  {holdingsQuery.data?.map((h) => {
                    const gain = Number(h.unrealized_gain);
                    return (
                      <button
                        key={h.id}
                        type="button"
                        onClick={() => setSelectedHolding(h)}
                        className="flex w-full items-center justify-between py-3 text-left hover:bg-slate-50 dark:hover:bg-slate-800/50"
                      >
                        <div>
                          <p className="font-semibold">{h.symbol}</p>
                          <p className="text-xs text-slate-500">{h.instrument_name}</p>
                        </div>
                        <div className="text-right tabular-nums">
                          <p className="font-medium">{formatUSD(h.market_value)}</p>
                          <p className={`text-xs ${gain >= 0 ? "text-[#047857]" : "text-rose-700"}`}>
                            {gain >= 0 ? "▲ +" : "▼ "}
                            {formatUSD(gain)}
                          </p>
                        </div>
                      </button>
                    );
                  })}
                </div>
              )}

              {selectedHolding && (
                <div className="border-t border-slate-200 pt-4 dark:border-slate-800">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Tax Lots — {selectedHolding.symbol}
                  </h3>
                  {lotsQuery.isLoading ? (
                    <LoadingState label="Loading tax lots..." />
                  ) : (
                    <div className="mt-2 divide-y divide-slate-200 text-xs tabular-nums dark:divide-slate-800">
                      {lotsQuery.data?.map((lot) => (
                        <div key={lot.id} className="flex justify-between py-2">
                          <span>{lot.acquired_date} ({lot.term})</span>
                          <span>{Number(lot.quantity).toFixed(2)} sh @ {formatUSD(lot.cost_basis_per_unit)}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Approval Decision Drawer */}
      {selectedApproval && (
        <div role="dialog" aria-modal="true" aria-label="Review approval request" className="fixed inset-0 z-50 flex justify-end bg-black/40 backdrop-blur-[1px]">
          <div className="animate-drawer h-full w-full max-w-md bg-white p-6 shadow-xl dark:bg-slate-900">
            <div className="flex items-center justify-between border-b border-slate-200 pb-3 dark:border-slate-800">
              <h2 className="text-lg font-semibold capitalize">Review {selectedApproval.workflow_type}</h2>
              <button type="button" onClick={() => setSelectedApproval(null)}>
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="mt-4 space-y-4">
              <p className="text-sm text-slate-600 dark:text-slate-300">
                {String(selectedApproval.payload_snapshot.summary ?? selectedApproval.target_type)}
              </p>
              <label className="block text-xs font-medium">
                Decision Reason
                <textarea
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  rows={3}
                  className="mt-1 w-full rounded-lg border border-slate-300 p-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                />
              </label>
              {decisionError && <p className="text-xs text-rose-700">{decisionError}</p>}
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={decideMut.isPending}
                  onClick={() => decideMut.mutate({ id: selectedApproval.id, decision: "approved", note: reason })}
                  className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-full bg-[#5B4CE6] py-2 text-xs font-medium text-white"
                >
                  <Check className="h-3.5 w-3.5" /> Approve
                </button>
                <button
                  type="button"
                  disabled={decideMut.isPending}
                  onClick={() => decideMut.mutate({ id: selectedApproval.id, decision: "rejected", note: reason })}
                  className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-full bg-rose-700 py-2 text-xs font-medium text-white"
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
