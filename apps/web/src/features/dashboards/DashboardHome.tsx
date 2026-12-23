import { useQuery } from "@tanstack/react-query";
import { ChevronRight, X } from "lucide-react";
import { useState } from "react";
import { AccountItem, api, formatUSD, HoldingItem, UserMe } from "../../api/client";
import { EmptyState, ErrorState, LoadingState } from "../../components/states/StandardStates";
import { NetWorthTimeline } from "./NetWorthTimeline";

export function DashboardHome({ user }: { user: UserMe }) {
  const isInstitutional = user.active_user_group === "institutional";
  const isInternal = user.active_user_group === "internal";

  const [selectedTimelineIdx, setSelectedTimelineIdx] = useState(5);
  const [selectedAccount, setSelectedAccount] = useState<AccountItem | null>(null);
  const [selectedHolding, setSelectedHolding] = useState<HoldingItem | null>(null);
  const [monthlyAdd, setMonthlyAdd] = useState(2500);
  const [returnPct, setReturnPct] = useState(6.5);

  const timelineQuery = useQuery({
    queryKey: ["net-worth-timeline", user.user_id],
    queryFn: api.getNetWorthTimeline,
    enabled: !isInstitutional,
  });

  const accountsQuery = useQuery({
    queryKey: ["accounts", user.user_id],
    queryFn: api.listAccounts,
    enabled: !isInstitutional,
  });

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

  const goalsQuery = useQuery({
    queryKey: ["goals", user.user_id],
    queryFn: api.listGoals,
    enabled: !isInstitutional,
  });

  const plansQuery = useQuery({
    queryKey: ["plans", user.user_id],
    queryFn: api.listPlans,
    enabled: isInstitutional || isInternal,
  });

  const advisorQuery = useQuery({
    queryKey: ["advisor-workstation", user.user_id],
    queryFn: api.getAdvisorWorkstation,
    enabled: isInternal,
  });

  const firstPlanId = plansQuery.data?.[0]?.id;
  const fiduciaryQuery = useQuery({
    queryKey: ["fiduciary-compliance", firstPlanId],
    queryFn: () => api.getPlanFiduciaryCompliance(firstPlanId!),
    enabled: Boolean(firstPlanId && isInstitutional),
  });

  const points = timelineQuery.data ?? [];
  const safeIdx = Math.min(selectedTimelineIdx, Math.max(points.length - 1, 0));

  return (
    <div className="space-y-6">
      <div>
        <p className="text-xs font-medium uppercase tracking-wider text-[#0F6E6A] dark:text-teal-400">
          {user.active_user_group} workspace
        </p>
        <h1 className="mt-1 font-serif text-2xl font-semibold text-[#14213D] dark:text-white">
          Welcome, {user.full_name}
        </h1>
      </div>

      {/* INDIVIDUAL / INTERNAL: Net Worth Timeline + Accounts + Goals */}
      {!isInstitutional && (
        <>
          {timelineQuery.isLoading ? (
            <LoadingState label="Loading net-worth timeline..." />
          ) : (
            <NetWorthTimeline
              points={points}
              selectedIndex={safeIdx}
              onSelectIndex={setSelectedTimelineIdx}
            />
          )}

          <section className="space-y-3">
            <h2 className="font-serif text-lg font-semibold">Accounts (Click to Drill Down)</h2>
            {accountsQuery.isLoading ? (
              <LoadingState label="Loading accounts..." />
            ) : accountsQuery.isError ? (
              <ErrorState message={(accountsQuery.error as Error).message} />
            ) : (accountsQuery.data?.length ?? 0) === 0 ? (
              <EmptyState title="No Accounts" description="No accounts linked in your scope." />
            ) : (
              <div className="grid gap-3 sm:grid-cols-2">
                {accountsQuery.data?.map((acct) => {
                  const isLiability = acct.account_category === "liability";
                  return (
                    <button
                      key={acct.id}
                      type="button"
                      onClick={() => {
                        setSelectedAccount(acct);
                        setSelectedHolding(null);
                      }}
                      className={`group flex items-center justify-between rounded-xl border border-slate-200/80 border-l-4 bg-white p-4 text-left shadow-2xs transition hover:-translate-y-0.5 hover:shadow-sm dark:border-slate-800 dark:bg-slate-900 ${
                        isLiability ? "border-l-rose-600" : "border-l-[#0F6E6A]"
                      }`}
                    >
                      <div>
                        <span className="inline-block rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                          {acct.account_type} • {acct.account_mask}
                        </span>
                        <p className="mt-1.5 font-medium text-[#14213D] group-hover:text-[#0F6E6A] dark:text-white">
                          {acct.name}
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <span
                          className={`font-serif text-lg font-semibold tabular-nums ${
                            isLiability
                              ? "text-rose-700 dark:text-rose-400"
                              : "text-[#14213D] dark:text-white"
                          }`}
                        >
                          {formatUSD(acct.market_value)}
                        </span>
                        <ChevronRight className="h-4 w-4 text-slate-400 transition group-hover:translate-x-0.5 group-hover:text-[#0F6E6A]" />
                      </div>
                    </button>
                  );
                })}
              </div>
            )}
          </section>

          {/* Goals + Live Scenario Sliders */}
          {(goalsQuery.data?.length ?? 0) > 0 && (
            <section className="rounded-2xl border border-slate-200/90 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-serif text-lg font-semibold">Goals & Scenario Explorer</h2>
                <span className="rounded-full bg-[#A8823A]/15 px-2.5 py-0.5 text-xs font-medium text-[#A8823A]">
                  Simulation Only — Not Book of Record
                </span>
              </div>
              {goalsQuery.data?.map((g) => {
                const funded = Number(g.funded_amount);
                const target = Number(g.target_amount);
                const years = 12;
                const r = returnPct / 100 / 12;
                const projected =
                  funded * Math.pow(1 + r, years * 12) +
                  monthlyAdd * ((Math.pow(1 + r, years * 12) - 1) / r);
                const pct = Math.min(100, Math.round((funded / Math.max(target, 1)) * 100));
                return (
                  <div key={g.id} className="mt-4 space-y-3 border-t border-slate-100 pt-4 dark:border-slate-800">
                    <div className="flex flex-wrap items-baseline justify-between gap-2">
                      <div>
                        <p className="font-medium">{g.name}</p>
                        <p className="text-xs text-slate-500">Target Date: {g.target_date}</p>
                      </div>
                      <p className="text-sm tabular-nums">
                        Funded: <strong>{formatUSD(funded)}</strong> / {formatUSD(target)} ({pct}%)
                      </p>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-[#F3F6F8] dark:bg-slate-800">
                      <div
                        className="h-full rounded-full bg-[#0F6E6A] transition-all duration-300"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                    <div className="grid gap-4 sm:grid-cols-2">
                      <label className="text-xs">
                        Monthly Contribution: <strong className="tabular-nums">{formatUSD(monthlyAdd)}</strong>
                        <input
                          type="range"
                          min={0}
                          max={10000}
                          step={250}
                          value={monthlyAdd}
                          onChange={(e) => setMonthlyAdd(Number(e.target.value))}
                          className="mt-1 w-full accent-[#0F6E6A]"
                        />
                      </label>
                      <label className="text-xs">
                        Expected Annual Return: <strong className="tabular-nums">{returnPct.toFixed(1)}%</strong>
                        <input
                          type="range"
                          min={2}
                          max={10}
                          step={0.5}
                          value={returnPct}
                          onChange={(e) => setReturnPct(Number(e.target.value))}
                          className="mt-1 w-full accent-[#0F6E6A]"
                        />
                      </label>
                    </div>
                    <p className="text-xs text-[#0F6E6A] tabular-nums dark:text-teal-400">
                      Projected {years}-Year Value: <strong>{formatUSD(projected)}</strong>
                    </p>
                  </div>
                );
              })}
            </section>
          )}
        </>
      )}

      {/* INTERNAL: Advisor Workstation */}
      {isInternal && advisorQuery.data && (
        <section className="rounded-2xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h2 className="font-serif text-lg font-semibold">Advisor Workstation & Rebalance Preview</h2>
            <span className="text-xs text-slate-500">{advisorQuery.data.method_version}</span>
          </div>
          <p className="mt-1 text-sm tabular-nums">
            Total Advised Assets: <strong>{formatUSD(advisorQuery.data.total_aum)}</strong> across{" "}
            {advisorQuery.data.assigned_households} household(s)
          </p>
          <div className="mt-3 divide-y divide-slate-200 dark:divide-slate-800">
            {advisorQuery.data.rebalance_previews.map((t) => (
              <div key={t.symbol} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm">
                <div>
                  <span className="font-semibold">{t.action}</span> {t.symbol} —{" "}
                  <span className="text-xs text-slate-500">{t.tax_impact_note}</span>
                </div>
                <span className="font-medium tabular-nums">{formatUSD(t.estimated_amount)}</span>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* INSTITUTIONAL: Plans + 3(38) Fiduciary & Form 5500 */}
      {isInstitutional && (
        <section className="space-y-4">
          <h2 className="font-serif text-lg font-semibold">Institutional Plan & 3(38) Oversight</h2>
          {plansQuery.data?.map((plan) => (
            <div
              key={plan.id}
              className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900"
            >
              <p className="text-xs uppercase tracking-wider text-[#0F6E6A]">
                {plan.plan_type} • Fiduciary {plan.fiduciary_type.replace("_", "(") + ")"}
              </p>
              <h3 className="mt-1 font-serif text-lg font-semibold">{plan.plan_name}</h3>
              {fiduciaryQuery.data && (
                <div className="mt-3 grid gap-3 border-t border-slate-100 pt-3 text-xs sm:grid-cols-3 dark:border-slate-800">
                  <div>
                    <span className="text-slate-500">IPS Status:</span>{" "}
                    <strong>{fiduciaryQuery.data.ips_status}</strong>
                  </div>
                  <div>
                    <span className="text-slate-500">Form 5500:</span>{" "}
                    <strong>{fiduciaryQuery.data.form_5500_status}</strong>
                  </div>
                  <div>
                    <span className="text-slate-500">ADP/ACP:</span>{" "}
                    <strong>{fiduciaryQuery.data.adp_acp_status}</strong>
                  </div>
                </div>
              )}
            </div>
          ))}
        </section>
      )}

      {/* Account -> Holding -> Tax Lot Drill-Down Drawer */}
      {selectedAccount && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Account drill-down"
          className="fixed inset-0 z-50 flex justify-end bg-black/40"
        >
          <div className="h-full w-full max-w-lg overflow-y-auto bg-white p-6 shadow-xl dark:bg-slate-900">
            <div className="flex items-center justify-between border-b border-slate-200 pb-3 dark:border-slate-800">
              <div>
                <p className="text-xs uppercase text-slate-500">{selectedAccount.account_type}</p>
                <h2 className="font-serif text-lg font-semibold">{selectedAccount.name}</h2>
              </div>
              <button type="button" aria-label="Close drill-down" onClick={() => setSelectedAccount(null)}>
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="mt-4 space-y-4">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Holdings
              </h3>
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
                          <p className={`text-xs ${gain >= 0 ? "text-[#0F6E6A]" : "text-rose-700"}`}>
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
                          <span>
                            {lot.acquired_date} ({lot.term})
                          </span>
                          <span>
                            {Number(lot.quantity).toFixed(2)} sh @ {formatUSD(lot.cost_basis_per_unit)}
                          </span>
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
    </div>
  );
}
