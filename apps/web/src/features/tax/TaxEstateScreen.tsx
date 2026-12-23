import { useQuery } from "@tanstack/react-query";
import { api, formatUSD } from "../../api/client";
import { ErrorState, LoadingState } from "../../components/states/StandardStates";

export function TaxEstateScreen() {
  const query = useQuery({
    queryKey: ["tax-summary"],
    queryFn: api.getTaxSummary,
  });

  if (query.isLoading) return <LoadingState label="Loading tax & estate summary..." />;
  if (query.isError) return <ErrorState message={(query.error as Error).message} />;
  const data = query.data!;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-serif text-2xl font-semibold">Tax, Estate & Philanthropy</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Harvesting candidates, wash-sale monitoring, estate documents, and DAF giving.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs uppercase tracking-wider text-slate-500">Estimated RMD</p>
          <p className="mt-1 font-serif text-2xl font-semibold tabular-nums">
            {formatUSD(data.estimated_rmd)}
          </p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs uppercase tracking-wider text-slate-500">Donor-Advised Fund</p>
          <p className="mt-1 font-serif text-2xl font-semibold tabular-nums text-[#0F6E6A]">
            {formatUSD(data.daf_balance)}
          </p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs uppercase tracking-wider text-slate-500">Estate Plan</p>
          <p className="mt-1 text-sm font-medium">{data.estate_plan_status}</p>
        </div>
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="font-serif text-lg font-semibold">Tax-Loss Harvesting Opportunities</h2>
        <div className="mt-3 divide-y divide-slate-200 dark:divide-slate-800">
          {data.tlh_opportunities.map((op) => (
            <div key={op.symbol} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
              <div>
                <span className="font-semibold">{op.symbol}</span> → Replace with{" "}
                <span className="font-semibold text-[#0F6E6A]">{op.replacement_symbol}</span>
              </div>
              <div className="flex items-center gap-3 tabular-nums">
                <span className="text-rose-700">{formatUSD(op.unrealized_loss)}</span>
                <span className="rounded-full bg-[#0F6E6A]/10 px-2.5 py-0.5 text-xs text-[#0F6E6A]">
                  {op.wash_sale_clear ? "Wash-Sale Clear" : "30-Day Window"}
                </span>
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
