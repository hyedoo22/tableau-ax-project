"use client";

import type { KpiCard } from "@/types";
import KpiCardComponent from "./KpiCard";

interface Props {
  kpis:          KpiCard[];
  selectedKpi?:  string;
  onKpiSelect?:  (kpiId: string) => void;
  loading?:      boolean;
  error?:        string | null;
  platform?:     string;
  period?:       string;
  /** Anomaly flag strings from the backend (e.g. "brand_mention_rate_low"). */
  anomalies?:    string[];
}

function Skeleton() {
  return (
    <div className="h-[88px] animate-pulse rounded-lg border border-slate-200 bg-slate-100" />
  );
}

/**
 * Determine whether a KPI card should show the anomaly indicator.
 * Anomaly flag names start with the KPI id (e.g. "brand_mention_rate_low"
 * maps to kpi.id = "brand_mention_rate").
 */
function kpiHasAnomaly(kpiId: string, anomalies: string[]): boolean {
  return anomalies.some(flag => flag.startsWith(kpiId));
}

export default function KpiBar({
  kpis, selectedKpi, onKpiSelect, loading, error, platform, period, anomalies = [],
}: Props) {
  return (
    <section className="border-b border-slate-200 bg-white px-6 py-3">
      {/* Meta row */}
      <div className="mb-2 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold uppercase tracking-wide text-slate-400">
            GEO KPIs
          </span>
          {anomalies.length > 0 && (
            <span className="flex items-center gap-1 rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-700">
              <span className="h-1.5 w-1.5 rounded-full bg-amber-500 inline-block" />
              {anomalies.length} alert{anomalies.length !== 1 ? "s" : ""}
            </span>
          )}
        </div>
        {(platform || period) && (
          <span className="text-xs text-slate-400">
            {platform && platform !== "all" ? platform : "All Platforms"}
            {period && ` · ${period}`}
          </span>
        )}
      </div>

      {/* Cards row */}
      {error ? (
        <p className="text-sm text-red-500">
          Could not load KPIs — is the backend running?
        </p>
      ) : (
        <div className="grid grid-cols-5 gap-3">
          {loading
            ? Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} />)
            : kpis.map(kpi => (
                <KpiCardComponent
                  key={kpi.id}
                  kpi={kpi}
                  isSelected={kpi.id === selectedKpi}
                  hasAnomaly={kpiHasAnomaly(kpi.id, anomalies)}
                  onClick={() => onKpiSelect?.(kpi.id)}
                />
              ))}
        </div>
      )}
    </section>
  );
}
