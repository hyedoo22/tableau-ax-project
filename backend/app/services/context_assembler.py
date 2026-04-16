"""
Context assembler: builds the structured AiContext object.

Combines:
  - Latest KPI snapshot for the requested platform
  - All-platform baseline (for trend delta computation)
  - Per-platform comparison table (for cross-platform questions)
  - Per-KPI narrative (pre-computed status + business insight)
  - Active dashboard filters (passed from frontend)
  - Rule-based recommended actions with embedded metric values

The resulting AiContext is injected into every AI answer call,
grounding the LLM in real data rather than generic knowledge.
"""

from __future__ import annotations
import json
from sqlalchemy.orm import Session

from app.models.orm import GeoKpiSummary
from app.models.schemas import AiContext, ChatContextRequest, KpiNarrative


# ── KPI thresholds ────────────────────────────────────────────────────────────
# (warning_threshold, healthy_threshold)
# Values below warning → "warning", below healthy → "below_target", else "healthy"

_THRESHOLDS: dict[str, tuple[float, float]] = {
    "brand_mention_rate": (0.40, 0.60),
    "top_mention_rate":   (0.15, 0.30),
    "citation_share":     (0.25, 0.45),
    "accuracy_score":     (0.60, 0.80),
    "competitive_gap":    (0.00, 0.10),   # negative gap = warning
}

# ── Anomaly → recommended action ─────────────────────────────────────────────
# Actions include {value} placeholder filled with the actual KPI value at assembly time.

_ACTION_TEMPLATES: dict[str, str] = {
    "brand_mention_rate_low":   (
        "Brand Mention Rate is {{bmr}}% — below the 40% threshold. "
        "Publish authoritative content targeting high-traffic GEO queries to increase brand presence."
    ),
    "competitive_gap_negative": (
        "Competitive Gap is {{gap}}pp — competitors currently outpace the brand. "
        "Audit competitor citation sources and develop equivalent or superior content assets."
    ),
    "top_mention_rate_low":     (
        "Top Mention Rate is {{tmr}}% — below the 15% threshold. "
        "Improve content depth and E-E-A-T signals to achieve first-position mentions."
    ),
    "accuracy_score_low":       (
        "Accuracy Score is {{acc}}% — below the 60% threshold. "
        "Review brand messaging alignment; AI responses may be misrepresenting the brand."
    ),
}

# ── One-line insights per (kpi_id, status) ───────────────────────────────────

_INSIGHTS: dict[tuple[str, str], str] = {
    ("brand_mention_rate", "warning"):      "Below 40% alert threshold — brand presence needs urgent attention.",
    ("brand_mention_rate", "below_target"): "Approaching target range — continued content investment is paying off.",
    ("brand_mention_rate", "healthy"):      "Strong brand presence across AI engine responses.",
    ("top_mention_rate", "warning"):        "Brand rarely achieves first-position mentions — structural content gap.",
    ("top_mention_rate", "below_target"):   "First-position visibility is growing but below the 30% target.",
    ("top_mention_rate", "healthy"):        "Brand frequently appears as the leading mention.",
    ("citation_share", "warning"):          "Brand content is underrepresented in AI citations — expand owned assets.",
    ("citation_share", "below_target"):     "Citation coverage is moderate; targeted link-building may help.",
    ("citation_share", "healthy"):          "Good citation presence across AI-generated responses.",
    ("accuracy_score", "warning"):          "AI responses contain brand inaccuracies — review messaging and facts.",
    ("accuracy_score", "below_target"):     "Accuracy is improving but occasional misrepresentation still detected.",
    ("accuracy_score", "healthy"):          "Brand is represented accurately in AI responses.",
    ("competitive_gap", "warning"):         "Competitors outperform the brand in AI mention frequency.",
    ("competitive_gap", "below_target"):    "Competitive gap is narrow — differentiate content to strengthen lead.",
    ("competitive_gap", "healthy"):         "Brand leads competitors in AI mention frequency.",
}


# ── Public entry point ────────────────────────────────────────────────────────

def assemble_context(db: Session, request: ChatContextRequest) -> AiContext:
    platform = (request.platform or "all").strip()

    # 1. Fetch the requested platform summary
    summary: GeoKpiSummary | None = _latest(db, platform)

    # 2. Fetch the all-platform baseline (for delta computation)
    baseline: GeoKpiSummary | None = (
        _latest(db, "all") if platform != "all" else None
    )

    # 3. No data at all
    if summary is None:
        return AiContext(
            selected_kpi=request.selected_kpi,
            kpi_snapshot={},
            kpi_narratives={},
            trend_deltas={},
            platform_comparison={},
            active_filters=request.active_filters,
            platform=platform,
            period="N/A",
            summary_metrics={},
            anomalies=["no_data_available"],
            recommended_actions=[
                "No data found for this platform. "
                "Run the pipeline first: python -m pipeline.run_pipeline"
            ],
            evidence_level="none",
        )

    # 4. Build KPI snapshot dict
    snapshot = _build_snapshot(summary)

    # 5. Compute trend deltas vs. baseline
    trend_deltas = _build_deltas(snapshot, baseline)

    # 6. Per-KPI narratives
    narratives = _build_narratives(snapshot, trend_deltas)

    # 7. Platform comparison table
    platform_comparison = _build_comparison(db)

    # 8. Anomalies + actions
    anomalies = json.loads(summary.anomaly_flags or "[]")
    actions   = _build_actions(anomalies, snapshot)

    # 9. Evidence level
    evidence_level = _evidence_level(summary)

    return AiContext(
        selected_kpi=request.selected_kpi,
        kpi_snapshot=snapshot,
        kpi_narratives={k: v.model_dump() for k, v in narratives.items()},
        trend_deltas=trend_deltas,
        platform_comparison=platform_comparison,
        active_filters=request.active_filters,
        platform=platform,
        period=f"{summary.period_start} → {summary.period_end}",
        summary_metrics=snapshot,
        anomalies=anomalies,
        recommended_actions=actions,
        evidence_level=evidence_level,
    )


# ── Private helpers ───────────────────────────────────────────────────────────

def _latest(db: Session, platform: str) -> GeoKpiSummary | None:
    return (
        db.query(GeoKpiSummary)
        .filter(GeoKpiSummary.platform == platform)
        .order_by(GeoKpiSummary.computed_at.desc())
        .first()
    )


def _build_snapshot(s: GeoKpiSummary) -> dict:
    return {
        "brand_mention_rate":  s.brand_mention_rate,
        "top_mention_rate":    s.top_mention_rate,
        "citation_share":      s.citation_share,
        "accuracy_score":      s.accuracy_score,   # may be None
        "competitive_gap":     s.competitive_gap,
        "avg_mention_order":   s.avg_mention_order, # may be None
        "total_observations":  s.total_observations,
    }


def _build_deltas(snapshot: dict, baseline: GeoKpiSummary | None) -> dict:
    """
    Compute delta = current_platform_value − all_platform_value.
    Only meaningful when a specific platform is selected.
    Returns {} when baseline is None (i.e. we're already viewing "all").
    """
    if baseline is None:
        return {}

    baseline_snap = _build_snapshot(baseline)
    deltas: dict[str, float] = {}

    for kpi_id in ("brand_mention_rate", "top_mention_rate",
                   "citation_share", "accuracy_score", "competitive_gap"):
        curr = snapshot.get(kpi_id)
        base = baseline_snap.get(kpi_id)
        if curr is not None and base is not None:
            deltas[kpi_id] = round(curr - base, 4)

    return deltas


def _build_narratives(
    snapshot: dict,
    deltas: dict,
) -> dict[str, KpiNarrative]:
    narratives: dict[str, KpiNarrative] = {}

    for kpi_id in ("brand_mention_rate", "top_mention_rate",
                   "citation_share", "accuracy_score", "competitive_gap"):
        value = snapshot.get(kpi_id)

        if value is None:
            narratives[kpi_id] = KpiNarrative(
                value_str="N/A",
                status="no_data",
                delta_str=None,
                insight="Not assessed — add accuracy_flag values to enable this metric."
                        if kpi_id == "accuracy_score"
                        else "No data available.",
            )
            continue

        # Status
        warn, ok = _THRESHOLDS.get(kpi_id, (0.0, 1.0))
        if value < warn:
            status = "warning"
        elif value >= ok:
            status = "healthy"
        else:
            status = "below_target"

        # Value string
        sign = "+" if kpi_id == "competitive_gap" and value >= 0 else ""
        value_str = f"{sign}{value * 100:.1f}%"

        # Delta string
        delta = deltas.get(kpi_id)
        delta_str = None
        if delta is not None:
            dsign = "+" if delta >= 0 else ""
            delta_str = f"{dsign}{delta * 100:.1f}pp vs. all-platform baseline"

        insight = _INSIGHTS.get((kpi_id, status), f"{value_str}")

        narratives[kpi_id] = KpiNarrative(
            value_str=value_str,
            status=status,
            delta_str=delta_str,
            insight=insight,
        )

    return narratives


def _build_comparison(db: Session) -> dict:
    """
    Return {platform: {brand_mention_rate, competitive_gap}} for all platforms.
    Uses the latest summary row per platform.
    """
    rows: list[GeoKpiSummary] = (
        db.query(GeoKpiSummary)
        .order_by(GeoKpiSummary.platform, GeoKpiSummary.computed_at.desc())
        .all()
    )
    seen: set[str] = set()
    result: dict[str, dict] = {}
    for row in rows:
        if row.platform in seen:
            continue
        seen.add(row.platform)
        result[row.platform] = {
            "brand_mention_rate": row.brand_mention_rate,
            "top_mention_rate":   row.top_mention_rate,
            "citation_share":     row.citation_share,
            "accuracy_score":     row.accuracy_score,
            "competitive_gap":    row.competitive_gap,
            "total_observations": row.total_observations,
        }
    return result


def _build_actions(anomalies: list[str], snapshot: dict) -> list[str]:
    """
    Build action strings from anomaly flags, embedding the actual KPI value
    so the LLM (and the action text itself) cites real numbers.
    """
    bmr = snapshot.get("brand_mention_rate") or 0.0
    tmr = snapshot.get("top_mention_rate")   or 0.0
    acc = snapshot.get("accuracy_score")
    gap = snapshot.get("competitive_gap")    or 0.0

    actions: list[str] = []
    for flag in anomalies:
        template = _ACTION_TEMPLATES.get(flag)
        if not template:
            continue
        action = (
            template
            .replace("{{bmr}}", f"{bmr * 100:.1f}")
            .replace("{{tmr}}", f"{tmr * 100:.1f}")
            .replace("{{acc}}", f"{acc * 100:.1f}" if acc is not None else "N/A")
            .replace("{{gap}}", f"{gap * 100:+.1f}")
        )
        actions.append(action)
    return actions


def _evidence_level(s: GeoKpiSummary) -> str:
    if s.total_observations is None or s.total_observations == 0:
        return "none"
    if s.total_observations < 10:
        return "partial"
    return "full"
