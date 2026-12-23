import { useQuery } from "@tanstack/react-query";
import { api, UserMe } from "../../api/client";
import { EmptyState, ErrorState, LoadingState, StaleDataBanner } from "../../components/states/StandardStates";
import { TrustCue } from "../../components/trust/TrustCue";

export function DashboardHome({ user }: { user: UserMe }) {
  const isInstitutional = user.active_user_group === "institutional";

  const householdsQuery = useQuery({
    queryKey: ["households", user.user_id],
    queryFn: api.listHouseholds,
    enabled: !isInstitutional,
  });

  const plansQuery = useQuery({
    queryKey: ["plans", user.user_id],
    queryFn: api.listPlans,
    enabled: isInstitutional || user.active_user_group === "internal",
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-[#0F6E6A] dark:text-teal-400">
            {user.active_user_group} workspace
          </p>
          <h1 className="mt-1 font-serif text-2xl font-semibold text-[#14213D] dark:text-white">
            Welcome, {user.full_name}
          </h1>
        </div>
        <TrustCue asOf="2026-12-23 12:00 UTC" source="Nexgile Local SQLite (Test Data)" />
      </div>

      <StaleDataBanner asOf="2026-12-23 12:00 UTC" />

      {!isInstitutional && (
        <section className="space-y-3">
          <h2 className="font-serif text-lg font-semibold">Authorized Households</h2>
          {householdsQuery.isLoading ? (
            <LoadingState label="Loading authorized households..." />
          ) : householdsQuery.isError ? (
            <ErrorState
              message={(householdsQuery.error as Error).message}
              onRetry={() => householdsQuery.refetch()}
            />
          ) : (householdsQuery.data?.length ?? 0) === 0 ? (
            <EmptyState
              title="No Households Assigned"
              description="No households are currently linked to your profile."
            />
          ) : (
            <div className="grid gap-4 sm:grid-cols-2">
              {householdsQuery.data?.map((hh) => (
                <div
                  key={hh.id}
                  className="rounded-xl border border-slate-200/80 bg-white p-5 shadow-2xs dark:border-slate-800 dark:bg-slate-900"
                >
                  <p className="text-xs uppercase tracking-wider text-[#A8823A]">{hh.tier}</p>
                  <h3 className="mt-1 font-serif text-lg font-semibold">{hh.name}</h3>
                  <p className="mt-3 text-xs text-slate-500">
                    Net Worth Timeline & Account Aggregation launch in Phase 1.
                  </p>
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      {(isInstitutional || user.active_user_group === "internal") && (
        <section className="space-y-3">
          <h2 className="font-serif text-lg font-semibold">Authorized Retirement Plans</h2>
          {plansQuery.isLoading ? (
            <LoadingState label="Loading retirement plans..." />
          ) : plansQuery.isError ? (
            <ErrorState
              message={(plansQuery.error as Error).message}
              onRetry={() => plansQuery.refetch()}
            />
          ) : (plansQuery.data?.length ?? 0) === 0 ? (
            <EmptyState
              title="No Retirement Plans"
              description="No institutional retirement plans are assigned to your account."
            />
          ) : (
            <div className="grid gap-4 sm:grid-cols-2">
              {plansQuery.data?.map((plan) => (
                <div
                  key={plan.id}
                  className="rounded-xl border border-slate-200/80 bg-white p-5 shadow-2xs dark:border-slate-800 dark:bg-slate-900"
                >
                  <p className="text-xs uppercase tracking-wider text-[#0F6E6A]">
                    {plan.plan_type} • Fiduciary {plan.fiduciary_type.replace("_", "(") + ")"}
                  </p>
                  <h3 className="mt-1 font-serif text-lg font-semibold">{plan.plan_name}</h3>
                  <p className="mt-3 text-xs text-slate-500">
                    Sponsor & 3(38) fiduciary analytics launch in Phase 5.
                  </p>
                </div>
              ))}
            </div>
          )}
        </section>
      )}
    </div>
  );
}
