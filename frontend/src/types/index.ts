/**
 * Shared TypeScript types.
 * Mirror backend/app/models/schemas.py — keep in sync.
 */

// ── KPI ───────────────────────────────────────────────────────────────────

export interface KpiCard {
  id:          string;
  label:       string;
  value:       number;
  formatted:   string;
  unit:        string;
  trend:       "up" | "down" | "flat";
  delta?:      number;
  description: string;
}

export interface KpisResponse {
  kpis:               KpiCard[];
  platform:           string;
  period_start:       string;
  period_end:         string;
  total_observations: number;
  last_updated:       string;
  anomalies:          string[];
}

// ── Dashboard / Tableau ───────────────────────────────────────────────────

export interface DashboardFilter {
  field: string;
  value: string;
}

/** A mark (data point) selected inside the Tableau viz. */
export interface SelectedMark {
  field:  string;
  value:  string;
}

/**
 * Live state of the Tableau embed.
 * Updated by Embedding API v3 event handlers.
 */
export interface TableauVizState {
  isReady:       boolean;
  activeFilters: DashboardFilter[];
  selectedMarks: SelectedMark[];
  currentView?:  string;
}

export interface DashboardContextResponse {
  active_filters:    DashboardFilter[];
  selected_platform?: string;
  selected_period?:   string;
  tableau_view_url?:  string;
  summary_metrics:    Record<string, unknown>;
}

// ── Chat ──────────────────────────────────────────────────────────────────

export interface KpiNarrative {
  value_str:  string;
  status:     "healthy" | "below_target" | "warning" | "no_data";
  delta_str:  string | null;
  insight:    string;
}

export interface AiContext {
  selected_kpi?:        string;
  kpi_snapshot:         Record<string, number | null>;
  kpi_narratives:       Record<string, KpiNarrative>;
  trend_deltas:         Record<string, number>;
  platform_comparison:  Record<string, Record<string, number | null>>;
  active_filters:       DashboardFilter[];
  platform:             string;
  period:               string;
  summary_metrics:      Record<string, number | null>;
  anomalies:            string[];
  recommended_actions:  string[];
  evidence_level:       "full" | "partial" | "none";
}

export interface ChatRequest {
  question:    string;
  context?:    AiContext;
  session_id?: string;
}

export interface ChatResponse {
  answer:               string;
  grounded_on:          string[];
  suggested_follow_ups: string[];
  session_id?:          string;
}

// ── UI state ──────────────────────────────────────────────────────────────

export interface ChatMessage {
  id:          number;
  role:        "user" | "assistant";
  content:     string;
  groundedOn?: string[];
  isError?:    boolean;
}
