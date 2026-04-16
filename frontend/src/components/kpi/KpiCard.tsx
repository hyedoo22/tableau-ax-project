"use client";

import type { KpiCard as KpiCardType } from "@/types";

interface Props {
  kpi:         KpiCardType;
  isSelected?: boolean;
  hasAnomaly?: boolean;
  onClick?:    () => void;
}

const TREND_ICON = { up: "↑", down: "↓", flat: "—" } as const;
const TREND_COLOR = {
  up:   "text-emerald-600",
  down: "text-red-500",
  flat: "text-slate-400",
} as const;

export default function KpiCard({ kpi, isSelected, hasAnomaly, onClick }: Props) {
  return (
    <button
      onClick={onClick}
      title={kpi.description}
      className={[
        "relative flex flex-col gap-1 rounded-lg border px-4 py-3 text-left transition-all",
        "hover:shadow-md hover:border-blue-300 cursor-pointer",
        isSelected
          ? "border-blue-500 bg-blue-50 shadow-sm ring-1 ring-blue-200"
          : hasAnomaly
          ? "border-amber-300 bg-amber-50/30"
          : "border-slate-200 bg-white",
      ].join(" ")}
    >
      {/* Anomaly indicator dot */}
      {hasAnomaly && !isSelected && (
        <span
          className="absolute right-2 top-2 h-2 w-2 rounded-full bg-amber-400"
          title="Anomaly detected"
        />
      )}

      {/* Label */}
      <span className="text-xs font-medium uppercase tracking-wide text-slate-500 pr-3">
        {kpi.label}
      </span>

      {/* Value + trend */}
      <div className="flex items-end gap-2">
        <span className="text-2xl font-bold text-slate-900 tabular-nums">
          {kpi.formatted}
        </span>
        <span className={`mb-0.5 text-sm font-semibold ${TREND_COLOR[kpi.trend]}`}>
          {TREND_ICON[kpi.trend]}
          {kpi.delta != null && (
            <span className="ml-0.5 text-xs">
              {Math.abs(kpi.delta * 100).toFixed(1)}pp
            </span>
          )}
        </span>
      </div>

      {/* Footer row */}
      <div className="flex items-center gap-1.5 min-h-[16px]">
        {isSelected ? (
          <span className="text-xs text-blue-600 font-medium">Focused in chat ↓</span>
        ) : hasAnomaly ? (
          <span className="text-xs text-amber-600 font-medium">⚠ Alert</span>
        ) : null}
      </div>
    </button>
  );
}
