"use client";

import { useState, useCallback } from "react";
import type { TableauVizState, DashboardFilter, SelectedMark } from "@/types";

const INITIAL_STATE: TableauVizState = {
  isReady:       false,
  activeFilters: [],
  selectedMarks: [],
  currentView:   undefined,
};

/**
 * Manages all mutable state that comes from the Tableau embed.
 *
 * In the real embed, this state is driven by Embedding API v3 events:
 *   - firstinteractive  → markVizReady()
 *   - filterchanged     → setFilters()
 *   - markselectionchanged → setSelectedMarks()
 *
 * In mock mode (no viz URL), the MockDashboard component calls the same
 * setters so the chat context stays wired regardless of embed status.
 *
 * The returned vizState is passed directly into ChatPanel so every question
 * is answered in the context of what the user is currently looking at.
 */
export function useTableauContext() {
  const [vizState, setVizState] = useState<TableauVizState>(INITIAL_STATE);

  /** Called once when the Tableau viz fires 'firstinteractive'. */
  const markVizReady = useCallback(() =>
    setVizState(s => ({ ...s, isReady: true })), []);

  /** Replace the full active filter list. */
  const setFilters = useCallback((filters: DashboardFilter[]) =>
    setVizState(s => ({ ...s, activeFilters: filters })), []);

  /** Upsert a single filter value (add or replace by field name). */
  const upsertFilter = useCallback((field: string, value: string) =>
    setVizState(s => ({
      ...s,
      activeFilters: [
        ...s.activeFilters.filter(f => f.field !== field),
        { field, value },
      ],
    })), []);

  /** Remove a single filter by field name. */
  const removeFilter = useCallback((field: string) =>
    setVizState(s => ({
      ...s,
      activeFilters: s.activeFilters.filter(f => f.field !== field),
    })), []);

  /** Replace the mark selection list. */
  const setSelectedMarks = useCallback((marks: SelectedMark[]) =>
    setVizState(s => ({ ...s, selectedMarks: marks })), []);

  /** Set the current view/sheet name. */
  const setCurrentView = useCallback((view: string) =>
    setVizState(s => ({ ...s, currentView: view })), []);

  /** Clear all filters and marks (e.g. user clicks "Reset"). */
  const clearAll = useCallback(() =>
    setVizState(s => ({ ...s, activeFilters: [], selectedMarks: [] })), []);

  return {
    vizState,
    markVizReady,
    setFilters,
    upsertFilter,
    removeFilter,
    setSelectedMarks,
    setCurrentView,
    clearAll,
  };
}
