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
GEO PAPER METRICS  (Aggarwal et al., KDD 2024 — arXiv:2311.09735)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
position_adjusted_score  [PAWC-inspired]
  = MEAN( 1/log2(mention_order + 1) ) for brand-mentioned rows
  → Weights earlier mentions higher. Range [0,1]; 1 = always ranked #1.
  Paper result: best GEO methods improved PAWC by up to +41%.

share_of_voice
  = brand_n / (brand_n + competitor_n)
  → Brand's share of all AI mentions (brand + competitor combined).
  Industry formula: (Your Citations ÷ Total Citations) × 100.

sentiment_score
  = (positive×1.0 + neutral×0.5 + negative×0.0) / brand_n
  → Weighted sentiment among brand-mentioned responses. Range [0,1].

subjective_impression_score  [paper's 7 sub-metrics mapped to CSV signals]
  Proxy mapping:
    s1 relevance       ← sentiment_score
    s2 influence       ← brand citation rate (brand rows with citation_domain / brand_n)
    s3 uniqueness      ← content_type diversity (unique types / 5)
    s4 position        ← position quality (1 - (avg_order-1)/4), clamped [0,1]
    s5 volume          ← brand_mention_rate
    s6 click_likelihood← citation_share
    s7 diversity       ← topic_category diversity (unique cats / 10)
  Final score = mean(s1…s7). Range [0,1].
  Paper result: best methods improved Subjective Impression by +28%.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

ANOMALY THRESHOLDS
  brand_mention_rate          < 0.40  → brand_mention_rate_low
  competitive_gap             < 0.00  → competitive_gap_negative
  top_mention_rate            < 0.15  → top_mention_rate_low
  accuracy_score              < 0.60  → accuracy_score_low  (only if score exists)
  position_adjusted_score     < 0.50  → position_quality_low
  share_of_voice              < 0.30  → share_of_voice_low  (only if computable)
  sentiment_score             < 0.40  → sentiment_below_target (only if computable)
  subjective_impression_score < 0.40  → impression_below_target
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import json
import math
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

    # ── GEO Paper metrics (Aggarwal et al., KDD 2024) ────────────────────
    brand_rows = [r for r in rows if r.brand_mentioned]

    # 1. Position-Adjusted Score (PAWC-inspired)
    #    weight = 1 / log2(mention_order + 1); max=1.0 when order=1
    pos_weights = []
    for r in brand_rows:
        if r.mention_order is not None and r.mention_order > 0:
            pos_weights.append(1.0 / math.log2(r.mention_order + 1))
    position_adjusted_score = (
        round(sum(pos_weights) / len(brand_rows), 4)
        if brand_rows else None
    )

    # 2. Share of Voice
    sov_denom = brand_n + competitor_n
    share_of_voice = round(brand_n / sov_denom, 4) if sov_denom > 0 else None

    # 3. Sentiment Score (weighted among brand-mentioned rows)
    if brand_rows:
        pos_s = sum(1 for r in brand_rows if r.sentiment_tone == "positive")
        neu_s = sum(1 for r in brand_rows if r.sentiment_tone == "neutral")
        # negative contributes 0 — no explicit count needed
        sentiment_score = round(
            (pos_s * 1.0 + neu_s * 0.5) / len(brand_rows), 4
        )
    else:
        sentiment_score = None

    # 4. Subjective Impression Score — 7 sub-metrics → mean
    #    s1 relevance        ← sentiment_score
    s1 = sentiment_score if sentiment_score is not None else 0.5

    #    s2 influence        ← brand citations / brand_n
    brand_with_cite = sum(1 for r in brand_rows if r.citation_domain)
    s2 = brand_with_cite / len(brand_rows) if brand_rows else 0.0

    #    s3 uniqueness       ← content_type variety (max 5 types)
    _CONTENT_TYPES = {"recommendation", "comparison", "review", "listing", "explanation"}
    observed_types = {r.content_type for r in brand_rows if r.content_type}
    s3 = len(observed_types & _CONTENT_TYPES) / len(_CONTENT_TYPES)

    #    s4 position quality ← 1 - (avg_order - 1) / 4, clamped [0,1]
    if avg_mention_order is not None:
        s4 = max(0.0, min(1.0, 1.0 - (avg_mention_order - 1.0) / 4.0))
    else:
        s4 = 0.0

    #    s5 volume           ← brand_mention_rate
    s5 = bmr

    #    s6 click likelihood ← citation_share
    s6 = cs

    #    s7 diversity        ← topic_category variety (normalised to 10)
    _MAX_TOPIC_CATS = 10
    observed_cats = {r.topic_category for r in rows if r.topic_category}
    s7 = min(len(observed_cats) / _MAX_TOPIC_CATS, 1.0)

    subjective_impression_score = round((s1 + s2 + s3 + s4 + s5 + s6 + s7) / 7.0, 4)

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
    # GEO paper thresholds
    if position_adjusted_score is not None and position_adjusted_score < 0.50:
        anomalies.append("position_quality_low")
    if share_of_voice is not None and share_of_voice < 0.30:
        anomalies.append("share_of_voice_low")
    if sentiment_score is not None and sentiment_score < 0.40:
        anomalies.append("sentiment_below_target")
    if subjective_impression_score < 0.40:
        anomalies.append("impression_below_target")

    return {
        "brand_mention_rate":           round(bmr,            4),
        "top_mention_rate":             round(tmr,            4),
        "citation_share":               round(cs,             4),
        "accuracy_score":               round(accuracy_score, 4) if accuracy_score is not None else None,
        "competitive_gap":              round(gap,            4),
        "avg_mention_order":            avg_mention_order,
        # GEO paper metrics
        "position_adjusted_score":      position_adjusted_score,
        "share_of_voice":               share_of_voice,
        "sentiment_score":              sentiment_score,
        "subjective_impression_score":  subjective_impression_score,
        "total_observations":           total,
        "anomaly_flags":                json.dumps(anomalies),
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
