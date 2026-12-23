import { ArrowUpRight, Table } from "lucide-react";
import { useState } from "react";
import { formatUSD, NetWorthPoint } from "../../api/client";
import { TrustCue } from "../../components/trust/TrustCue";

export function NetWorthTimeline({
  points,
  selectedIndex,
  onSelectIndex,
}: {
  points: NetWorthPoint[];
  selectedIndex: number;
  onSelectIndex: (idx: number) => void;
}) {
  const [showTable, setShowTable] = useState(false);

  if (points.length === 0) return null;

  const safeIdx = Math.min(selectedIndex, points.length - 1);
  const active = points[safeIdx];
  const baseline = points[0];
  const delta = Number(active.net_worth) - Number(baseline.net_worth);
  const deltaPct =
    Number(baseline.net_worth) !== 0 ? (delta / Math.abs(Number(baseline.net_worth))) * 100 : 0;

  const values = points.map((p) => Number(p.net_worth));
  const minVal = Math.min(...values) * 0.96;
  const maxVal = Math.max(...values) * 1.02;
  const span = Math.max(maxVal - minVal, 1);

  const width = 680;
  const height = 185;
  const padX = 28;
  const padTop = 18;
  const padBottom = 26;
  const chartH = height - padTop - padBottom;

  const coords = points.map((p, i) => {
    const x =
      points.length === 1 ? width / 2 : (i / (points.length - 1)) * (width - padX * 2) + padX;
    const y = padTop + chartH - ((Number(p.net_worth) - minVal) / span) * chartH;
    return { x, y, point: p };
  });

  const linePoints = coords.map((c) => `${c.x},${c.y}`).join(" ");
  const areaPath =
    coords.length > 0
      ? `M ${coords[0].x},${padTop + chartH} L ${coords
          .map((c) => `${c.x},${c.y}`)
          .join(" L ")} L ${coords[coords.length - 1].x},${padTop + chartH} Z`
      : "";
  const activeCoord = coords[safeIdx];

  return (
    <section className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-xs dark:border-slate-800 dark:bg-slate-900">
      <div className="border-b border-slate-100 bg-gradient-to-r from-[#14213D]/[0.03] via-transparent to-[#0F6E6A]/[0.04] px-6 py-5 dark:border-slate-800 dark:from-[#14213D]/40">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
          <div>
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold uppercase tracking-widest text-slate-500">
                Household Net Worth
              </span>
              <span className="rounded-full bg-[#14213D]/5 px-2 py-0.5 text-[11px] font-medium tabular-nums text-[#14213D] dark:bg-slate-800 dark:text-slate-300">
                As of {active.as_of_date}
              </span>
            </div>

            <div className="mt-1.5 flex flex-wrap items-baseline gap-3">
              <p className="font-serif text-4xl font-semibold tracking-tight tabular-nums text-[#14213D] dark:text-white">
                {formatUSD(active.net_worth)}
              </p>
              <span
                className={`inline-flex items-center gap-0.5 rounded-full px-2.5 py-0.5 text-xs font-semibold tabular-nums ${
                  delta >= 0
                    ? "bg-[#0F6E6A]/10 text-[#0F6E6A] dark:bg-teal-950/60 dark:text-teal-300"
                    : "bg-rose-50 text-rose-700 dark:bg-rose-950/50 dark:text-rose-300"
                }`}
              >
                <ArrowUpRight className="h-3.5 w-3.5" />
                {delta >= 0 ? "+" : ""}
                {formatUSD(delta)} ({deltaPct >= 0 ? "+" : ""}
                {deltaPct.toFixed(1)}%)
              </span>
            </div>

            <div className="mt-3 flex flex-wrap gap-6 text-xs tabular-nums">
              <div className="flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full bg-[#0F6E6A]" />
                <span className="text-slate-500">Total Assets</span>
                <strong className="text-[#14213D] dark:text-slate-200">
                  {formatUSD(active.assets_total)}
                </strong>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full bg-rose-600" />
                <span className="text-slate-500">Total Liabilities</span>
                <strong className="text-rose-700 dark:text-rose-400">
                  {formatUSD(active.liabilities_total)}
                </strong>
              </div>
            </div>
          </div>

          <div className="flex flex-col items-start gap-2 sm:items-end">
            <TrustCue asOf={active.as_of_date} source="Account Balance Snapshots (Mock Custodian)" />
            <button
              type="button"
              onClick={() => setShowTable((s) => !s)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-[#14213D] shadow-2xs transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
            >
              <Table className="h-3.5 w-3.5 text-[#0F6E6A]" />
              {showTable ? "Show Chart" : "Table Alternative"}
            </button>
          </div>
        </div>
      </div>

      <div className="px-6 py-5">
        {!showTable ? (
          <div>
            <svg
              viewBox={`0 0 ${width} ${height}`}
              role="img"
              aria-label="Interactive Net Worth Timeline"
              className="h-48 w-full overflow-visible"
            >
              <defs>
                <linearGradient id="nw-area-grad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#0F6E6A" stopOpacity="0.22" />
                  <stop offset="100%" stopColor="#0F6E6A" stopOpacity="0.0" />
                </linearGradient>
              </defs>

              {[0.25, 0.5, 0.75].map((pct) => {
                const gy = padTop + chartH * pct;
                return (
                  <line
                    key={pct}
                    x1={padX}
                    x2={width - padX}
                    y1={gy}
                    y2={gy}
                    stroke="currentColor"
                    className="text-slate-200/70 dark:text-slate-800"
                    strokeDasharray="3 4"
                  />
                );
              })}

              {activeCoord && (
                <line
                  x1={activeCoord.x}
                  x2={activeCoord.x}
                  y1={padTop}
                  y2={padTop + chartH}
                  stroke="#A8823A"
                  strokeWidth="1"
                  strokeDasharray="3 3"
                />
              )}

              <path d={areaPath} fill="url(#nw-area-grad)" />
              <polyline
                fill="none"
                stroke="#0F6E6A"
                strokeWidth="2.75"
                strokeLinecap="round"
                strokeLinejoin="round"
                points={linePoints}
              />

              {coords.map((c, idx) => {
                const isSelected = idx === safeIdx;
                return (
                  <g
                    key={c.point.as_of_date}
                    className="cursor-pointer"
                    onClick={() => onSelectIndex(idx)}
                  >
                    {isSelected && (
                      <circle cx={c.x} cy={c.y} r={10} fill="#A8823A" fillOpacity="0.2" />
                    )}
                    <circle
                      cx={c.x}
                      cy={c.y}
                      r={isSelected ? 5.5 : 3.5}
                      fill={isSelected ? "#A8823A" : "#14213D"}
                      stroke="#FFFFFF"
                      strokeWidth="2"
                    />
                    <text
                      x={c.x}
                      y={height - 4}
                      textAnchor="middle"
                      className={`text-[10px] tabular-nums ${
                        isSelected
                          ? "fill-[#14213D] font-semibold dark:fill-white"
                          : "fill-slate-400"
                      }`}
                    >
                      {c.point.as_of_date.slice(5)}
                    </text>
                  </g>
                );
              })}
            </svg>

            <div className="mt-3 flex items-center gap-3 rounded-lg bg-[#F3F6F8] px-3 py-2 dark:bg-slate-800/60">
              <label className="text-xs font-medium text-slate-600 dark:text-slate-300" htmlFor="nw-scrubber">
                Timeline Scrubber
              </label>
              <input
                id="nw-scrubber"
                type="range"
                min={0}
                max={points.length - 1}
                value={safeIdx}
                onChange={(e) => onSelectIndex(Number(e.target.value))}
                className="flex-1 accent-[#0F6E6A]"
              />
              <span className="text-xs font-medium tabular-nums text-[#14213D] dark:text-slate-200">
                {active.as_of_date}
              </span>
            </div>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                <tr>
                  <th className="py-2">Date</th>
                  <th className="py-2 text-right">Assets</th>
                  <th className="py-2 text-right">Liabilities</th>
                  <th className="py-2 text-right">Net Worth</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 tabular-nums dark:divide-slate-800">
                {points.map((p, idx) => (
                  <tr
                    key={p.as_of_date}
                    onClick={() => onSelectIndex(idx)}
                    className={`cursor-pointer transition hover:bg-slate-50 dark:hover:bg-slate-800/50 ${
                      idx === safeIdx ? "bg-[#0F6E6A]/5 font-medium" : ""
                    }`}
                  >
                    <td className="py-2.5">{p.as_of_date}</td>
                    <td className="py-2.5 text-right text-[#0F6E6A]">{formatUSD(p.assets_total)}</td>
                    <td className="py-2.5 text-right text-rose-700">{formatUSD(p.liabilities_total)}</td>
                    <td className="py-2.5 text-right font-semibold">{formatUSD(p.net_worth)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
