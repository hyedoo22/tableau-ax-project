"""
KPI service: reads geo_kpi_summary → formats 5 KpiCard objects for the API.

Card display order:
  1. Brand Mention Rate
  2. Top Mention Rate
  3. Citation Share
  4. Accuracy Score
  5. Competitive Gap

avg_mention_order is stored in the DB for Tableau drill-down
but is not surfaced as a top-bar card.
"""

import json
from sqlalchemy.orm import Session
from app.models.orm import GeoKpiSummary
from app.models.schemas import KpiCard, KpisResponse


# ── Card definitions ──────────────────────────────────────────────────────
# Order here = display order in the UI.

KPI_DEFS = [
    # ── Original 5 KPIs ──────────────────────────────────────────────────
    {
        "id":          "brand_mention_rate",
        "label":       "Brand Mention Rate",
        "unit":        "%",
        "description": (
            "% of AI responses that mentioned the brand anywhere. "
            "Core GEO visibility signal. Formula: brand_mentioned / total."
        ),
    },
    {
        "id":          "top_mention_rate",
        "label":       "Top Mention Rate",
        "unit":        "%",
        "description": (
            "% of responses where the brand appeared first (position 1). "
            "Formula: top_mention / total."
        ),
    },
    {
        "id":          "citation_share",
        "label":       "Citation Share",
        "unit":        "%",
        "description": (
            "% of AI responses that included any citation link. "
            "Formula: has_citation_domain / total."
        ),
    },
    {
        "id":          "accuracy_score",
        "label":       "Accuracy Score",
        "unit":        "%",
        "description": (
            "% of assessed brand mentions that were accurate or aligned. "
            "Formula: accurate_mentions / assessed_brand_mentions. "
            "Null if no observations have been assessed."
        ),
    },
    {
        "id":          "competitive_gap",
        "label":       "Competitive Gap",
        "unit":        "%",
        "description": (
            "Brand mention rate minus competitor mention rate. "
            "Positive = brand leads. Negative = competitors dominate. "
            "Formula: brand_mention_rate - competitor_mention_rate."
        ),
    },
    # ── GEO Paper KPIs (Aggarwal et al., KDD 2024) ───────────────────────
    {
        "id":          "position_adjusted_score",
        "label":       "Position-Adjusted Score",
        "unit":        "%",
        "description": (
            "PAWC-inspired metric. Weights each brand mention by 1/log2(rank+1), "
            "so earlier mentions score higher. Range 0–100%; 100% = always ranked #1. "
            "Paper (KDD 2024): best GEO strategies improved PAWC by up to +41%."
        ),
    },
    {
        "id":          "share_of_voice",
        "label":       "Share of Voice",
        "unit":        "%",
        "description": (
            "Brand's share of all AI mentions vs. competitors combined. "
            "Formula: brand_n / (brand_n + competitor_n). "
            ">50% = brand leads the conversation in AI responses."
        ),
    },
    {
        "id":          "sentiment_score",
        "label":       "Sentiment Score",
        "unit":        "%",
        "description": (
            "Weighted sentiment among brand-mentioned responses. "
            "positive=1.0, neutral=0.5, negative=0.0 — averaged across brand mentions. "
            "Target ≥ 40% (0.4). Null if no brand mentions."
        ),
    },
    {
        "id":          "subjective_impression_score",
        "label":       "Subjective Impression",
        "unit":        "%",
        "description": (
            "Composite of 7 sub-metrics from GEO paper (KDD 2024): "
            "relevance, influence, uniqueness, position quality, volume, "
            "click likelihood, and diversity. Each normalised to [0,1]; mean taken. "
            "Paper: best methods improved Subjective Impression by +28%."
        ),
    },
]


def _format(kpi_id: str, value: float | None, unit: str) -> str:
    """Format a KPI value for display in the UI."""
    if value is None:
        return "N/A"
    if unit == "%":
        # competitive_gap can be negative — show explicit sign
        if kpi_id == "competitive_gap":
            return f"{value * 100:+.1f}%"
        return f"{value * 100:.1f}%"
    return f"{value:.2f}"


def _trend(kpi_id: str, value: float | None) -> str:
    """
    Stub: returns 'flat' for all KPIs.
    Phase 5: compare current period vs. previous period summary row.
    """
    return "flat"


def get_kpi_cards(db: Session, platform: str = "all") -> KpisResponse:
    """
    Fetch the most recent KPI summary for the given platform
    and return it formatted as a list of KpiCard objects.

    Returns an empty-state response (no cards) if no data exists yet.
    Callers should check anomalies for the 'no_data' flag.
    """
    summary: GeoKpiSummary | None = (
        db.query(GeoKpiSummary)
        .filter(GeoKpiSummary.platform == platform)
        .order_by(GeoKpiSummary.computed_at.desc())
        .first()
    )

    if summary is None:
        return KpisResponse(
            kpis=[],
            platform=platform,
            period_start="",
            period_end="",
            total_observations=0,
            last_updated="",
            anomalies=["no_data"],
        )

    # Map ORM field names to values
    vals: dict[str, float | None] = {
        # Original KPIs
        "brand_mention_rate":           summary.brand_mention_rate,
        "top_mention_rate":             summary.top_mention_rate,
        "citation_share":               summary.citation_share,
        "accuracy_score":               summary.accuracy_score,
        "competitive_gap":              summary.competitive_gap,
        # GEO paper KPIs (Aggarwal et al., KDD 2024)
        "position_adjusted_score":      summary.position_adjusted_score,
        "share_of_voice":               summary.share_of_voice,
        "sentiment_score":              summary.sentiment_score,
        "subjective_impression_score":  summary.subjective_impression_score,
    }
    anomalies = json.loads(summary.anomaly_flags or "[]")

    cards = [
        KpiCard(
            id=d["id"],
            label=d["label"],
            value=round(vals[d["id"]], 4) if vals[d["id"]] is not None else 0.0,
            formatted=_format(d["id"], vals[d["id"]], d["unit"]),
            unit=d["unit"],
            trend=_trend(d["id"], vals[d["id"]]),
            delta=None,
            description=d["description"],
        )
        for d in KPI_DEFS
    ]

    return KpisResponse(
        kpis=cards,
        platform=platform,
        period_start=summary.period_start or "",
        period_end=summary.period_end or "",
        total_observations=summary.total_observations,
        last_updated=summary.computed_at.isoformat() if summary.computed_at else "",
        anomalies=anomalies,
    )
