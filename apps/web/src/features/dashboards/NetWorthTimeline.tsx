import { Table } from "lucide-react";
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

  const active = points[Math.min(selectedIndex, points.length - 1)];
  const values = points.map((p) => Number(p.net_worth));
  const minVal = Math.min(...values) * 0.96;
  const maxVal = Math.max(...values) * 1.02;
  const span = Math.max(maxVal - minVal, 1);

  const width = 640;
  const height = 160;
  const coords = points.map((p, i) => {
    const x = points.length === 1 ? width / 2 : (i / (points.length - 1)) * (width - 40) + 20;
    const y = height - 20 - ((Number(p.net_worth) - minVal) / span) * (height - 40);
    return { x, y, point: p };
  });
  const polyline = coords.map((c) => `${c.x},${c.y}`).join(" ");

  return (
    <section className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
            Household Net Worth • As of {active.as_of_date}
          </p>
          <p className="mt-1 font-serif text-3xl font-semibold tabular-nums text-[#14213D] dark:text-white">
            {formatUSD(active.net_worth)}
          </p>
          <div className="mt-2 flex flex-wrap gap-4 text-xs tabular-nums">
            <span className="text-[#0F6E6A] dark:text-teal-400">
              ▲ Assets: <strong>{formatUSD(active.assets_total)}</strong>
            </span>
            <span className="text-rose-700 dark:text-rose-400">
              ▼ Liabilities: <strong>{formatUSD(active.liabilities_total)}</strong>
            </span>
          </div>
        </div>

        <div className="flex flex-col items-start gap-2 sm:items-end">
          <TrustCue asOf={active.as_of_date} source="Account Balance Snapshots (Mock Custodian)" />
          <button
            type="button"
            onClick={() => setShowTable((s) => !s)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
          >
            <Table className="h-3.5 w-3.5" />
            {showTable ? "Show Chart" : "Table Alternative"}
          </button>
        </div>
      </div>

      {!showTable ? (
        <div className="mt-5">
          <svg
            viewBox={`0 0 ${width} ${height}`}
            role="img"
            aria-label="Interactive Net Worth Timeline"
            className="h-44 w-full overflow-visible"
          >
            <polyline
              fill="none"
              stroke="#0F6E6A"
              strokeWidth="2.5"
              points={polyline}
            />
            {coords.map((c, idx) => {
              const isSelected = idx === selectedIndex;
              return (
                <g
                  key={c.point.as_of_date}
                  className="cursor-pointer"
                  onClick={() => onSelectIndex(idx)}
                >
                  <circle
                    cx={c.x}
                    cy={c.y}
                    r={isSelected ? 6 : 4}
                    fill={isSelected ? "#A8823A" : "#14213D"}
                    stroke="#FFFFFF"
                    strokeWidth="2"
                  />
                  <text
                    x={c.x}
                    y={height - 2}
                    textAnchor="middle"
                    className="fill-slate-500 text-[10px] tabular-nums"
                  >
                    {c.point.as_of_date.slice(5)}
                  </text>
                </g>
              );
            })}
          </svg>
          <div className="mt-2 flex items-center gap-3">
            <label className="text-xs text-slate-500" htmlFor="nw-scrubber">
              Scrub Date:
            </label>
            <input
              id="nw-scrubber"
              type="range"
              min={0}
              max={points.length - 1}
              value={selectedIndex}
              onChange={(e) => onSelectIndex(Number(e.target.value))}
              className="flex-1 accent-[#0F6E6A]"
            />
          </div>
        </div>
      ) : (
        <div className="mt-4 overflow-x-auto">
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
                  className="cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800/50"
                >
                  <td className="py-2">{p.as_of_date}</td>
                  <td className="py-2 text-right text-[#0F6E6A]">{formatUSD(p.assets_total)}</td>
                  <td className="py-2 text-right text-rose-700">{formatUSD(p.liabilities_total)}</td>
                  <td className="py-2 text-right font-semibold">{formatUSD(p.net_worth)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
