"""
Pydantic schemas — API request/response contracts.
Keep in sync with frontend/src/types/index.ts.
"""

from pydantic import BaseModel, Field
from typing import Any, Optional, List


# ── KPI ───────────────────────────────────────────────────────────────────

class KpiCard(BaseModel):
    """A single KPI displayed as a card in the top bar."""
    id:          str             # machine key, e.g. "brand_mention_rate"
    label:       str             # display label
    value:       float           # raw numeric value
    formatted:   str             # pre-formatted for UI, e.g. "62.5%"
    unit:        str             # "%" | "x" | "#"
    trend:       str             # "up" | "down" | "flat"
    delta:       Optional[float] = None   # change vs. previous period
    description: str             # tooltip text


class KpisResponse(BaseModel):
    kpis:               List[KpiCard]
    platform:           str
    period_start:       str
    period_end:         str
    total_observations: int
    last_updated:       str
    anomalies:          List[str] = []


# ── Dashboard context ─────────────────────────────────────────────────────

class DashboardFilter(BaseModel):
    field: str
    value: str


class DashboardContextResponse(BaseModel):
    active_filters:    List[DashboardFilter] = []
    selected_platform: Optional[str] = None
    selected_period:   Optional[str] = None
    tableau_view_url:  Optional[str] = None
    summary_metrics:   dict = {}


# ── Chat ──────────────────────────────────────────────────────────────────

class ChatContextRequest(BaseModel):
    """Frontend sends this to assemble a fresh AI context object."""
    selected_kpi:   Optional[str]           = None
    active_filters: List[DashboardFilter]   = []
    platform:       str                     = "all"


class KpiNarrative(BaseModel):
    """
    Per-KPI interpretive metadata attached to AiContext.
    Gives the LLM pre-computed status and one-line business insight
    so it doesn't need to re-derive thresholds from raw numbers.
    """
    value_str:  str            # "62.5%"
    status:     str            # "healthy" | "below_target" | "warning" | "no_data"
    delta_str:  Optional[str]  # "+5.2pp vs. all-platform baseline" — None for 'all' scope
    insight:    str            # one-line business interpretation


class AiContext(BaseModel):
    """
    Structured context injected into every AI answer call.

    New fields (all optional with defaults for backward compat):
      kpi_narratives      — per-KPI status + insight, pre-computed by assembler
      trend_deltas        — {kpi_id: delta_float} vs. all-platform baseline
      platform_comparison — {platform: {kpi_id: value}} for cross-platform answers
      evidence_level      — "full" | "partial" | "none"; drives fallback phrasing
    """
    selected_kpi:        Optional[str]
    kpi_snapshot:        dict               # {kpi_id: float | None}
    kpi_narratives:      dict = {}          # {kpi_id: KpiNarrative dict}
    trend_deltas:        dict = {}          # {kpi_id: float} — delta vs baseline
    platform_comparison: dict = {}          # {platform: {kpi_id: float}}
    active_filters:      List[DashboardFilter]
    platform:            str
    period:              str
    summary_metrics:     dict
    anomalies:           List[str]
    recommended_actions: List[str]
    evidence_level:      str = "full"       # "full" | "partial" | "none"


class ChatRequest(BaseModel):
    question:   str                     = Field(..., min_length=1, max_length=500)
    context:    Optional[AiContext]     = None
    session_id: Optional[str]          = None


class ChatResponse(BaseModel):
    answer:               str
    grounded_on:          List[str] = []   # which KPI fields were referenced
    suggested_follow_ups: List[str] = []
    session_id:           Optional[str] = None
