"use client";

import { useState } from "react";
import { useKpis } from "@/hooks/useKpis";
import { useTableauContext } from "@/hooks/useTableauContext";
import KpiBar from "@/components/kpi/KpiBar";
import TableauEmbed from "@/components/tableau/TableauEmbed";
import ChatPanel from "@/components/chat/ChatPanel";

/**
 * Main application page.
 *
 * Layout:
 *   ┌─────────────────────────────────────────────────────────┐
 *   │  Header + platform selector                             │
 *   ├─────────────────────────────────────────────────────────┤
 *   │  KPI Bar (5 cards, anomaly indicators)                  │
 *   ├───────────────────────────────┬─────────────────────────┤
 *   │  Tableau Dashboard (left 2/3) │  AI Chat (right 1/3)   │
 *   └───────────────────────────────┴─────────────────────────┘
 *
 * State flow:
 *   selectedPlatform → useKpis → KpiBar
 *   selectedKpi      → ChatPanel chips + context
 *   vizState.activeFilters ← Tableau events → ChatPanel context
 *   vizState.selectedMarks ← Tableau mark clicks
 */
export default function HomePage() {
  const [selectedKpi,      setSelectedKpi]      = useState<string | undefined>();
  const [selectedPlatform, setSelectedPlatform] = useState("all");

  const { data: kpiData, loading, error } = useKpis(selectedPlatform);

  const {
    vizState,
    markVizReady,
    setFilters,
    setSelectedMarks,
  } = useTableauContext();

  const tableauViewUrl = process.env.NEXT_PUBLIC_TABLEAU_VIEW_URL;

  const PLATFORMS = ["all", "ChatGPT", "Perplexity", "Gemini", "Claude"];

  return (
    <div className="flex h-screen flex-col overflow-hidden">

      {/* ── Top navigation ────────────────────────────────────────────── */}
      <header className="flex items-center justify-between border-b border-slate-200 bg-white px-6 py-3 shadow-sm">
        <div className="flex items-center gap-3">
          <span className="text-lg font-bold text-blue-600">◈</span>
          <h1 className="text-base font-bold text-slate-800">
            Marketing Insight Copilot
          </h1>
          <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-500">
            GEO Analytics
          </span>
        </div>

        {/* Platform filter */}
        <div className="flex items-center gap-2">
          <label className="text-xs text-slate-400">Platform</label>
          <select
            value={selectedPlatform}
            onChange={e => {
              setSelectedPlatform(e.target.value);
              setSelectedKpi(undefined);
            }}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-100"
          >
            {PLATFORMS.map(p => (
              <option key={p} value={p}>
                {p === "all" ? "All Platforms" : p}
              </option>
            ))}
          </select>
        </div>
      </header>

      {/* ── KPI Bar ───────────────────────────────────────────────────── */}
      <KpiBar
        kpis={kpiData?.kpis ?? []}
        selectedKpi={selectedKpi}
        onKpiSelect={id => setSelectedKpi(prev => prev === id ? undefined : id)}
        loading={loading}
        error={error}
        platform={kpiData?.platform}
        period={
          kpiData?.period_start && kpiData?.period_end
            ? `${kpiData.period_start} → ${kpiData.period_end}`
            : undefined
        }
        anomalies={kpiData?.anomalies ?? []}
      />

      {/* ── Main content ──────────────────────────────────────────────── */}
      <main className="flex flex-1 overflow-hidden">

        {/* Left: Tableau dashboard (2/3) */}
        <section className="flex-[2] overflow-hidden border-r border-slate-200">
          <TableauEmbed
            viewUrl={tableauViewUrl}
            filters={vizState.activeFilters}
            onFirstInteractive={markVizReady}
            onFilterChange={setFilters}
            onMarkSelectionChanged={setSelectedMarks}
          />
        </section>

        {/* Right: AI chat panel (1/3) */}
        <section className="flex-[1] overflow-hidden">
          <ChatPanel
            selectedKpi={selectedKpi}
            activeFilters={vizState.activeFilters}
            platform={selectedPlatform}
          />
        </section>

      </main>
    </div>
  );
}
