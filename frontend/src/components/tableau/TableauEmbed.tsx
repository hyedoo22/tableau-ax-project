"use client";

import { useEffect, useRef, useState } from "react";
import type { DashboardFilter, SelectedMark } from "@/types";
import MockDashboard from "./MockDashboard";

// ── Custom element type declaration ───────────────────────────────────────
// Required for TypeScript to accept <tableau-viz> as a valid JSX element.
declare global {
  namespace JSX {
    interface IntrinsicElements {
      "tableau-viz": React.DetailedHTMLProps<
        React.HTMLAttributes<HTMLElement> & {
          src?:         string;
          toolbar?:     string;
          "hide-tabs"?: boolean;
          token?:       string;  // Connected App JWT — set when auth is wired
          width?:       string;
          height?:      string;
        },
        HTMLElement
      >;
    }
  }
}

// ── Embedding API v3 event types ──────────────────────────────────────────
// https://help.tableau.com/current/api/embedding_api/en-us/docs/embedding_api_event.html

interface FilterChangedDetail {
  fieldName:  string;
  newValues:  { value: string }[];
  worksheet:  string;
}

interface MarkSelectionDetail {
  marksCollection: {
    pairs: { fieldName: string; value: string }[];
  }[];
}

// ── Props ─────────────────────────────────────────────────────────────────

interface Props {
  /** Full Tableau view URL. Set NEXT_PUBLIC_TABLEAU_VIEW_URL in .env.local. */
  viewUrl?: string;
  /** Active filters to push back into the viz when they change. */
  filters?: DashboardFilter[];
  /** Fires once when the viz becomes fully interactive. */
  onFirstInteractive?: () => void;
  /** Fires when the user applies or changes a filter inside Tableau. */
  onFilterChange?:     (filters: DashboardFilter[]) => void;
  /** Fires when the user clicks a mark (data point) in the viz. */
  onMarkSelectionChanged?: (marks: SelectedMark[]) => void;
}

/**
 * Tableau Embedding API v3 container.
 *
 * ── How the real embed works ─────────────────────────────────────────────
 *
 * 1. Load the Embedding API v3 script once in _document.tsx or via <Script>:
 *      <script type="module"
 *        src="https://YOUR-SERVER/javascripts/api/tableau.embedding.3.latest.min.js"
 *      />
 *
 * 2. Use the <tableau-viz> custom element (declared above).
 *    The element is registered by the script above and handled by the browser.
 *
 * 3. Events are standard DOM CustomEvents:
 *      viz.addEventListener('firstinteractive', ...)
 *      viz.addEventListener('filterchanged', ...)       // user filters in Tableau
 *      viz.addEventListener('markselectionchanged', ...) // user clicks a mark
 *
 * 4. Outbound filter calls (from app → Tableau):
 *      viz.workbook.activeSheet.applyFilterAsync(field, values, 'replace')
 *    This is how the selected KPI or chat action updates the dashboard.
 *
 * 5. Auth (Connected App JWT):
 *    Set the `token` attribute on <tableau-viz> with a short-lived JWT from
 *    your Tableau server. See backend/app/services/ for the auth stub.
 *
 * ── Current MVP state ───────────────────────────────────────────────────
 *
 *   viewUrl not set → renders MockDashboard (fully functional, interactive filters)
 *   viewUrl set     → renders <tableau-viz> with all event hooks wired
 */
export default function TableauEmbed({
  viewUrl,
  filters = [],
  onFirstInteractive,
  onFilterChange,
  onMarkSelectionChanged,
}: Props) {
  const vizRef   = useRef<HTMLElement>(null);
  const [vizReady, setVizReady] = useState(false);

  // ── Wire Embedding API v3 events ────────────────────────────────────────
  useEffect(() => {
    const viz = vizRef.current;
    if (!viz || !viewUrl) return;

    // ① Viz is ready — unlock chat context that requires filter state
    function handleFirstInteractive() {
      setVizReady(true);
      onFirstInteractive?.();
    }

    // ② User applies or removes a filter inside the Tableau dashboard
    function handleFilterChanged(e: Event) {
      const detail = (e as CustomEvent<FilterChangedDetail>).detail;
      if (!detail) return;

      const newFilter: DashboardFilter = {
        field: detail.fieldName,
        value: detail.newValues.map(v => v.value).join(", "),
      };

      // Merge with existing filters (upsert by field name)
      const merged = [
        ...(filters ?? []).filter(f => f.field !== detail.fieldName),
        ...(detail.newValues.length > 0 ? [newFilter] : []),
      ];
      onFilterChange?.(merged);
    }

    // ③ User clicks a data point — useful for drilling into the AI chat
    function handleMarkSelectionChanged(e: Event) {
      const detail = (e as CustomEvent<MarkSelectionDetail>).detail;
      if (!detail) return;

      const marks: SelectedMark[] = detail.marksCollection.flatMap(mc =>
        mc.pairs.map(p => ({ field: p.fieldName, value: String(p.value) }))
      );
      onMarkSelectionChanged?.(marks);
    }

    viz.addEventListener("firstinteractive",    handleFirstInteractive);
    viz.addEventListener("filterchanged",       handleFilterChanged);
    viz.addEventListener("markselectionchanged",handleMarkSelectionChanged);

    return () => {
      viz.removeEventListener("firstinteractive",    handleFirstInteractive);
      viz.removeEventListener("filterchanged",       handleFilterChanged);
      viz.removeEventListener("markselectionchanged",handleMarkSelectionChanged);
    };
  }, [viewUrl]); // eslint-disable-line react-hooks/exhaustive-deps

  // ── Push outbound filters into the viz ─────────────────────────────────
  // Called when the app wants to apply a filter to the Tableau dashboard,
  // e.g. after the user selects a KPI card or submits a chat filter action.
  useEffect(() => {
    const viz = vizRef.current as any;
    if (!vizReady || !viz || !filters.length) return;

    const applyFilters = async () => {
      try {
        const sheet = await viz.workbook?.activeSheet;
        if (!sheet) return;
        for (const f of filters) {
          await sheet.applyFilterAsync(f.field, [f.value], "replace");
        }
      } catch (err) {
        console.warn("[TableauEmbed] applyFilterAsync failed:", err);
      }
    };

    applyFilters();
  }, [filters, vizReady]);

  // ── No URL: show interactive mock dashboard ─────────────────────────────
  if (!viewUrl) {
    return (
      <div className="flex h-full flex-col">
        <MockDashboard
          activeFilters={filters}
          onFilterChange={onFilterChange ?? (() => {})}
          onMarkSelection={(field, value) => onMarkSelectionChanged?.([{ field, value }])}
        />
      </div>
    );
  }

  // ── Real Tableau embed ──────────────────────────────────────────────────
  return (
    <div className="relative h-full w-full overflow-hidden">
      {/* Tableau Embedding API v3 custom element */}
      {/* The script src must be loaded once globally (e.g. in _document.tsx) */}
      {/* script: https://YOUR-SERVER/javascripts/api/tableau.embedding.3.latest.min.js */}
      {/*
        To activate:
        1. Add the <script type="module" src="..."> tag to your HTML head
        2. Set NEXT_PUBLIC_TABLEAU_VIEW_URL in .env.local
        3. Optionally set token={jwt} for Connected App auth
      */}
      <tableau-viz
        ref={vizRef as any}
        src={viewUrl}
        toolbar="hidden"
        hide-tabs
        width="100%"
        height="100%"
      />

      {/* Loading overlay — shown until firstinteractive fires */}
      {!vizReady && (
        <div className="absolute inset-0 flex items-center justify-center bg-white/80">
          <div className="flex flex-col items-center gap-3">
            <div className="h-6 w-6 animate-spin rounded-full border-2 border-blue-600 border-t-transparent" />
            <p className="text-sm text-slate-500">Loading dashboard…</p>
          </div>
        </div>
      )}

      {/* Active filter pills — overlaid bottom-left */}
      {vizReady && filters.length > 0 && (
        <div className="absolute bottom-3 left-3 flex flex-wrap gap-1">
          {filters.map(f => (
            <span
              key={f.field}
              className="rounded-full border border-blue-200 bg-blue-50 px-2 py-0.5 text-xs text-blue-700 shadow-sm"
            >
              {f.field}: {f.value}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
