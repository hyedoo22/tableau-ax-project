"""
Aggregation layer: geo_observations → geo_kpi_summary.

Produces one 'all' row + one row per platform. Clears previous summaries
before recomputing (full refresh on every pipeline run).

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
KPI FORMULAS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
brand_mention_rate
  = COUNT(brand_mentioned == True) / COUNT(all observations)
  → What % of AI responses included our brand anywhere?

top_mention_rate
  = COUNT(top_mention == True) / COUNT(all observations)
  → What % of AI responses put us in position 1?
  Note: top_mention is only True when mention_order == 1

citation_share
  = COUNT(citation_domain IS NOT NULL) / COUNT(all observations)
  → What % of responses cited any content (brand or otherwise)?
  To narrow to brand-only citations, filter citation_domain in Tableau.

accuracy_score
  = COUNT(accuracy_flag == True)
    / COUNT(accuracy_flag IS NOT NULL AND brand_mentioned == True)
  → Of the brand mentions that were assessed, what % were accurate?
  Returns None if no observations have been assessed.

competitive_gap
  = brand_mention_rate - competitor_mention_rate
  where competitor_mention_rate = COUNT(competitor_mentioned == True) / total
  → Positive = brand outpaces competitors. Negative = competitors dominate.

avg_mention_order  [stored for Tableau, not shown as top card]
  = MEAN(mention_order) WHERE brand_mentioned == True AND mention_order IS NOT NULL
  → On average, what position does our brand appear at? Lower = better.
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

ANOMALY THRESHOLDS
  brand_mention_rate  < 0.40  → brand_mention_rate_low
  competitive_gap     < 0.00  → competitive_gap_negative
  top_mention_rate    < 0.15  → top_mention_rate_low
  accuracy_score      < 0.60  → accuracy_score_low  (only if score exists)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app.db import SessionLocal
from backend.app.models.orm import GeoObservation, GeoKpiSummary


# ── Core computation ──────────────────────────────────────────────────────

def _kpis(rows: list) -> dict | None:
    """
    Compute all KPI values from a list of GeoObservation rows.

    Returns a dict ready to unpack into GeoKpiSummary(**kpis),
    or None if the input is empty.

    This function is pure (no DB access) so it can be unit-tested directly.
    """
    total = len(rows)
    if total == 0:
        return None

    # ── Raw counts ────────────────────────────────────────────────────────
    brand_n       = sum(1 for r in rows if r.brand_mentioned)
    competitor_n  = sum(1 for r in rows if r.competitor_mentioned)
    top_n         = sum(1 for r in rows if r.top_mention)
    citation_n    = sum(1 for r in rows if r.citation_domain)

    # ── Rate calculations ─────────────────────────────────────────────────
    bmr = brand_n      / total   # Brand Mention Rate
    cmr = competitor_n / total   # Competitor Mention Rate (internal, for gap)
    tmr = top_n        / total   # Top Mention Rate
    cs  = citation_n   / total   # Citation Share
    gap = bmr - cmr              # Competitive Gap (can be negative)

    # ── Accuracy Score ────────────────────────────────────────────────────
    # Only rows where brand_mentioned AND accuracy_flag is not null
    assessed = [
        r for r in rows
        if r.brand_mentioned and r.accuracy_flag is not None
    ]
    if assessed:
        accurate     = sum(1 for r in assessed if r.accuracy_flag is True)
        accuracy_score = accurate / len(assessed)
    else:
        accuracy_score = None   # No assessments available — return null, not 0

    # ── Avg mention order (Tableau dimension) ─────────────────────────────
    orders = [
        r.mention_order for r in rows
        if r.brand_mentioned and r.mention_order is not None
    ]
    avg_mention_order = round(sum(orders) / len(orders), 2) if orders else None

    # ── Anomaly detection ─────────────────────────────────────────────────
    anomalies = []
    if bmr < 0.40:
        anomalies.append("brand_mention_rate_low")
    if gap < 0.00:
        anomalies.append("competitive_gap_negative")
    if tmr < 0.15:
        anomalies.append("top_mention_rate_low")
    if accuracy_score is not None and accuracy_score < 0.60:
        anomalies.append("accuracy_score_low")

    return {
        "brand_mention_rate":  round(bmr,            4),
        "top_mention_rate":    round(tmr,            4),
        "citation_share":      round(cs,             4),
        "accuracy_score":      round(accuracy_score, 4) if accuracy_score is not None else None,
        "competitive_gap":     round(gap,            4),
        "avg_mention_order":   avg_mention_order,
        "total_observations":  total,
        "anomaly_flags":       json.dumps(anomalies),
    }


# ── Orchestration ─────────────────────────────────────────────────────────

def aggregate_all() -> int:
    """
    Read all geo_observations, compute KPIs, write to geo_kpi_summary.
    Deletes all existing summary rows before writing (full refresh).

    Returns the number of summary rows written.
    """
    db = SessionLocal()
    written = 0
    try:
        all_rows = db.query(GeoObservation).all()
        if not all_rows:
            print("[aggregate] No observation rows found — skipping.")
            return 0

        dates        = [r.observation_date for r in all_rows if r.observation_date]
        period_start = min(dates)
        period_end   = max(dates)
        now          = datetime.utcnow()

        # Full refresh — always recompute from scratch
        db.query(GeoKpiSummary).delete()

        # Cross-platform rollup
        kpis = _kpis(all_rows)
        if kpis:
            db.add(GeoKpiSummary(
                computed_at=now, period_start=period_start,
                period_end=period_end, platform="all", **kpis,
            ))
            written += 1

        # Per-platform breakdown
        for platform in sorted(set(r.platform for r in all_rows)):
            subset = [r for r in all_rows if r.platform == platform]
            kpis   = _kpis(subset)
            if kpis:
                db.add(GeoKpiSummary(
                    computed_at=now, period_start=period_start,
                    period_end=period_end, platform=platform, **kpis,
                ))
                written += 1

        db.commit()
    finally:
        db.close()
    return written
