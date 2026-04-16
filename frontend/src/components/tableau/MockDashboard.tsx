"use client";

import { useState } from "react";
import type { DashboardFilter } from "@/types";

// ── Static mock data (matches seed data ranges) ───────────────────────────

const PLATFORM_DATA = [
  { name: "ChatGPT",    bmr: 0.68, tmr: 0.38, color: "#3b82f6" },
  { name: "Perplexity", bmr: 0.35, tmr: 0.12, color: "#64748b" },
  { name: "Gemini",     bmr: 0.54, tmr: 0.27, color: "#10b981" },
  { name: "Claude",     bmr: 0.71, tmr: 0.40, color: "#8b5cf6" },
];

const TOPIC_DATA = [
  { name: "AI Tools",              bmr: 0.72, cs: 0.55 },
  { name: "SEO Analytics",         bmr: 0.58, cs: 0.42 },
  { name: "Content Optimization",  bmr: 0.61, cs: 0.38 },
  { name: "Reporting",             bmr: 0.49, cs: 0.30 },
  { name: "Data Visualization",    bmr: 0.44, cs: 0.25 },
];

// Monthly trend (Jan → Apr 2026)
const TREND_BMR  = [0.55, 0.58, 0.60, 0.63, 0.62];
const TREND_GAP  = [0.12, 0.15, 0.18, 0.21, 0.20];
const MONTHS     = ["Jan", "Feb", "Mar", "Apr", "Now"];

// ── Chart primitives ──────────────────────────────────────────────────────

function HBar({
  label, value, max, color,
}: {
  label: string; value: number; max: number; color: string;
}) {
  return (
    <div className="flex items-center gap-2">
      <span className="w-24 shrink-0 text-right text-xs text-slate-500 truncate">{label}</span>
      <div className="relative h-4 flex-1 overflow-hidden rounded-sm bg-slate-100">
        <div
          className="absolute left-0 top-0 h-full rounded-sm transition-all duration-700"
          style={{ width: `${(value / max) * 100}%`, backgroundColor: color }}
        />
      </div>
      <span className="w-9 shrink-0 text-xs font-medium text-slate-700 tabular-nums">
        {(value * 100).toFixed(0)}%
      </span>
    </div>
  );
}

function Sparkline({
  values, color = "#3b82f6", labels,
}: {
  values: number[]; color?: string; labels?: string[];
}) {
  const W = 280, H = 70, PAD = 10;
  const min  = Math.min(...values);
  const max  = Math.max(...values);
  const span = max - min || 0.01;
  const pts  = values.map((v, i) => [
    PAD + (i / (values.length - 1)) * (W - PAD * 2),
    H - PAD - ((v - min) / span) * (H - PAD * 2),
  ] as [number, number]);
  const d = pts.map(([x, y], i) => `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`).join(" ");
  const area = `${d} L${pts[pts.length - 1][0].toFixed(1)},${H} L${pts[0][0].toFixed(1)},${H} Z`;

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" style={{ height: 70 }}>
      {/* Area fill */}
      <path d={area} fill={color} fillOpacity={0.08} />
      {/* Line */}
      <path d={d} fill="none" stroke={color} strokeWidth="1.5" strokeLinejoin="round" />
      {/* Points */}
      {pts.map(([x, y], i) => (
        <circle key={i} cx={x} cy={y} r="2.5" fill={color} />
      ))}
      {/* Value labels */}
      {pts.map(([x, y], i) => (
        <text key={i} x={x} y={y - 6} textAnchor="middle" fontSize="8" fill={color}>
          {(values[i] * 100).toFixed(0)}%
        </text>
      ))}
      {/* X labels */}
      {labels && pts.map(([x], i) => (
        <text key={i} x={x} y={H - 1} textAnchor="middle" fontSize="8" fill="#94a3b8">
          {labels[i]}
        </text>
      ))}
    </svg>
  );
}

// ── Chart panels ──────────────────────────────────────────────────────────

function ChartPanel({
  title, children,
}: {
  title: string; children: React.ReactNode;
}) {
  return (
    <div className="flex flex-col rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
      <p className="mb-3 text-xs font-semibold uppercase tracking-wide text-slate-400">
        {title}
      </p>
      {children}
    </div>
  );
}

// ── Main component ────────────────────────────────────────────────────────

interface Props {
  activeFilters:   DashboardFilter[];
  onFilterChange:  (filters: DashboardFilter[]) => void;
  onMarkSelection?: (field: string, value: string) => void;
}

/**
 * Mock dashboard rendered when no Tableau view URL is configured.
 *
 * Purpose:
 *   - Makes the demo credible without a live Tableau server
 *   - Has interactive filter controls that propagate state to ChatPanel
 *     (same interface as real Tableau events)
 *   - Shows GEO KPI breakdowns that match the seed data
 *
 * When a real Tableau embed is connected, this component is replaced by
 * the <tableau-viz> element in TableauEmbed.tsx.
 */
export default function MockDashboard({ activeFilters, onFilterChange, onMarkSelection }: Props) {
  const PLATFORMS = ["All", "ChatGPT", "Perplexity", "Gemini", "Claude"];
  const TOPICS    = ["All", "AI Tools", "SEO Analytics", "Content Optimization", "Reporting"];

  const activePlatform = activeFilters.find(f => f.field === "Platform")?.value ?? "All";
  const activeTopic    = activeFilters.find(f => f.field === "Topic")?.value    ?? "All";

  function upsert(field: string, value: string) {
    const without = activeFilters.filter(f => f.field !== field);
    onFilterChange(value === "All" ? without : [...without, { field, value }]);
  }

  // Filter chart data to match active selections
  const platformRows = activePlatform === "All"
    ? PLATFORM_DATA
    : PLATFORM_DATA.filter(d => d.name === activePlatform);

  const topicRows = activeTopic === "All"
    ? TOPIC_DATA
    : TOPIC_DATA.filter(d => d.name === activeTopic);

  const maxBmr = Math.max(...platformRows.map(d => d.bmr));

  return (
    <div className="flex h-full flex-col bg-slate-50">

      {/* ── Filter bar ─────────────────────────────────────────────────── */}
      <div className="flex items-center gap-3 border-b border-slate-200 bg-white px-4 py-2">
        <span className="text-xs font-medium text-slate-400">Filters</span>

        <select
          value={activePlatform}
          onChange={e => upsert("Platform", e.target.value)}
          className="rounded border border-slate-300 bg-white px-2 py-1 text-xs text-slate-700 focus:outline-none focus:ring-1 focus:ring-blue-400"
        >
          {PLATFORMS.map(p => <option key={p}>{p}</option>)}
        </select>

        <select
          value={activeTopic}
          onChange={e => upsert("Topic", e.target.value)}
          className="rounded border border-slate-300 bg-white px-2 py-1 text-xs text-slate-700 focus:outline-none focus:ring-1 focus:ring-blue-400"
        >
          {TOPICS.map(t => <option key={t}>{t}</option>)}
        </select>

        <span className="text-xs text-slate-400">Jan 2026 – Apr 2026</span>

        {activeFilters.length > 0 && (
          <button
            onClick={() => onFilterChange([])}
            className="ml-auto text-xs text-slate-400 hover:text-red-500 transition-colors"
          >
            Clear filters ×
          </button>
        )}

        {/* Active filter pills */}
        {activeFilters.map(f => (
          <span
            key={f.field}
            className="flex items-center gap-1 rounded-full bg-blue-50 border border-blue-200 px-2 py-0.5 text-xs text-blue-700"
          >
            {f.field}: {f.value}
            <button
              onClick={() => upsert(f.field, "All")}
              className="leading-none text-blue-400 hover:text-blue-700"
            >×</button>
          </span>
        ))}

        <span className="ml-auto flex items-center gap-1 rounded bg-amber-50 border border-amber-200 px-2 py-0.5 text-xs text-amber-600">
          ⚠ Mock Mode
        </span>
      </div>

      {/* ── Chart grid ─────────────────────────────────────────────────── */}
      <div className="flex-1 overflow-y-auto p-4">
        <div className="grid grid-cols-2 gap-4 h-full">

          {/* Panel 1: Brand Mention Rate by Platform */}
          <ChartPanel title="Brand Mention Rate by Platform">
            <div className="space-y-2.5">
              {platformRows.map(d => (
                <button
                  key={d.name}
                  className="w-full text-left hover:opacity-80 transition-opacity"
                  onClick={() => {
                    upsert("Platform", d.name);
                    onMarkSelection?.("Platform", d.name);
                  }}
                >
                  <HBar label={d.name} value={d.bmr} max={maxBmr} color={d.color} />
                </button>
              ))}
            </div>
          </ChartPanel>

          {/* Panel 2: GEO Trend Over Time */}
          <ChartPanel title="Brand Mention Rate — Trend">
            <Sparkline values={TREND_BMR} labels={MONTHS} color="#3b82f6" />
            <div className="mt-2 flex gap-4">
              <div className="text-xs text-slate-500">
                <span className="font-medium text-blue-600">+12pp</span> vs. Jan
              </div>
              <div className="text-xs text-slate-500">
                Competitive Gap trend:
                <span className="ml-1 font-medium text-emerald-600">improving</span>
              </div>
            </div>
          </ChartPanel>

          {/* Panel 3: Citation Share by Topic */}
          <ChartPanel title="Citation Share by Topic">
            <div className="space-y-2.5">
              {topicRows.map((d, i) => (
                <button
                  key={d.name}
                  className="w-full text-left hover:opacity-80 transition-opacity"
                  onClick={() => {
                    upsert("Topic", d.name);
                    onMarkSelection?.("Topic", d.name);
                  }}
                >
                  <HBar
                    label={d.name}
                    value={d.cs}
                    max={Math.max(...topicRows.map(t => t.cs))}
                    color={["#3b82f6", "#60a5fa", "#93c5fd", "#bfdbfe", "#dbeafe"][i]}
                  />
                </button>
              ))}
            </div>
          </ChartPanel>

          {/* Panel 4: Competitive Gap Trend */}
          <ChartPanel title="Competitive Gap — Trend">
            <Sparkline values={TREND_GAP} labels={MONTHS} color="#10b981" />
            <div className="mt-2 grid grid-cols-2 gap-2">
              <div className="rounded bg-emerald-50 border border-emerald-200 p-2 text-center">
                <p className="text-xs text-slate-400">Current Gap</p>
                <p className="text-base font-bold text-emerald-700">+20.0pp</p>
              </div>
              <div className="rounded bg-slate-50 border border-slate-200 p-2 text-center">
                <p className="text-xs text-slate-400">Observations</p>
                <p className="text-base font-bold text-slate-700">80</p>
              </div>
            </div>
          </ChartPanel>

        </div>
      </div>

      {/* ── Footer ─────────────────────────────────────────────────────── */}
      <div className="border-t border-slate-200 bg-white px-4 py-1.5">
        <p className="text-xs text-slate-400">
          Mock dashboard — click bars to filter · wire{" "}
          <code className="rounded bg-slate-100 px-0.5 text-xs">NEXT_PUBLIC_TABLEAU_VIEW_URL</code>{" "}
          to embed a live Tableau view
        </p>
      </div>
    </div>
  );
}
