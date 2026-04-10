"use client";

import { FilterInstruction } from "@/lib/api";

interface TableauPanelProps {
  /** Active filter instruction received from AI chat. Displayed as a badge. */
  filterInstruction?: FilterInstruction;
}

/**
 * Left panel: Tableau dashboard embedding area.
 *
 * Currently shows a placeholder UI.
 *
 * Future integration steps:
 * 1. Load the Tableau Embedding API v3 script:
 *      <script src="https://your-tableau-server.com/javascripts/api/tableau.embedding.3.latest.min.js" />
 * 2. Replace the placeholder <div> with:
 *      <tableau-viz src={process.env.NEXT_PUBLIC_TABLEAU_VIEW_URL} ... />
 * 3. Get a reference to the viz and call applyFilterAsync() when filterInstruction changes.
 */
export default function TableauPanel({ filterInstruction }: TableauPanelProps) {
  return (
    <div className="flex h-full flex-col">
      {/* Panel header */}
      <div className="flex items-center justify-between border-b border-gray-200 bg-gray-50 px-4 py-2">
        <h2 className="text-xs font-semibold uppercase tracking-wide text-gray-500">
          Tableau Dashboard
        </h2>
        {/* Connection status badge */}
        <span className="rounded-full bg-yellow-100 px-2 py-0.5 text-xs text-yellow-700">
          Embedding API 미연결 (Mock)
        </span>
      </div>

      {/* Dashboard placeholder ─ replace with <tableau-viz> for real integration */}
      <div className="flex flex-1 flex-col items-center justify-center bg-gray-50">
        <div className="rounded-xl border-2 border-dashed border-gray-300 bg-white p-12 text-center shadow-sm">
          <div className="mb-4 text-7xl">📈</div>
          <p className="text-base font-semibold text-gray-600">
            Tableau Dashboard
          </p>
          <p className="mt-1 text-sm text-gray-400">
            Tableau Embedding API v3 연동 예정
          </p>
          <p className="mt-3 rounded bg-gray-100 px-3 py-1.5 text-xs text-gray-500 font-mono">
            {"<tableau-viz src={TABLEAU_VIEW_URL} />"}
          </p>
        </div>
      </div>

      {/* Active filter display ─ shown when AI returns a filter instruction */}
      {filterInstruction && (
        <div className="border-t border-blue-100 bg-blue-50 px-4 py-3">
          <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-blue-500">
            적용된 필터 (Mock)
          </p>
          <div className="flex items-center gap-2 text-sm text-blue-800">
            <span className="rounded bg-blue-100 px-2 py-0.5 font-medium">
              {filterInstruction.field}
            </span>
            <span className="text-blue-400">=</span>
            <span className="rounded bg-blue-100 px-2 py-0.5 font-medium">
              {String(filterInstruction.value)}
            </span>
            <span className="ml-auto rounded bg-blue-200 px-2 py-0.5 text-xs text-blue-600">
              {filterInstruction.action}
            </span>
          </div>
          {/* Future: call viz.getWorkbook().activeSheet.applyFilterAsync(...) here */}
        </div>
      )}
    </div>
  );
}
