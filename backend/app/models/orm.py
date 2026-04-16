"""
SQLAlchemy ORM models — single source of truth for DB schema.

Tables:
  geo_observations  — one row per raw GEO observation event
  geo_kpi_summary   — aggregated KPIs per period + platform

Schema change note:
  If geo_kpi_summary already exists in your DB (from a previous run),
  delete data/geo_copilot.db and re-run: python -m pipeline.run_pipeline
"""

from datetime import datetime
from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class GeoObservation(Base):
    """
    One GEO observation = one AI engine response to one query, evaluated for
    brand presence, citation, sentiment, and positioning signals.

    Key boolean flags:
      brand_mentioned      — brand appeared anywhere in the response
      top_mention          — brand appeared FIRST (mention_order == 1)
      competitor_mentioned — any named competitor appeared in the response
      accuracy_flag        — human or automated assessment of brand accuracy
                             (null = not assessed; True = accurate; False = inaccurate)
    """
    __tablename__ = "geo_observations"

    id               = Column(Integer, primary_key=True, autoincrement=True)
    ingested_at      = Column(DateTime, default=datetime.utcnow)
    source_file      = Column(String(255))

    # ── Query context ──────────────────────────────────────────────────────
    query_text       = Column(Text,        nullable=False)
    platform         = Column(String(50))  # ChatGPT | Perplexity | Gemini | Claude
    engine_version   = Column(String(50))
    observation_date = Column(String(10))  # YYYY-MM-DD

    # ── Brand signals ──────────────────────────────────────────────────────
    brand_mentioned      = Column(Boolean, default=False)
    competitor_mentioned = Column(Boolean, default=False)
    mention_order        = Column(Integer, nullable=True)  # 1 = first; null = not mentioned
    top_mention          = Column(Boolean, default=False)  # True only when mention_order == 1

    # ── Citation ───────────────────────────────────────────────────────────
    citation_domain  = Column(String(255), nullable=True)

    # ── Content metadata ───────────────────────────────────────────────────
    answer_summary   = Column(Text)
    topic_category   = Column(String(50))
    content_type     = Column(String(50))
    sentiment_tone   = Column(String(20))  # positive | neutral | negative
    accuracy_flag    = Column(Boolean,     nullable=True)  # null = not assessed

    # ── Audit ──────────────────────────────────────────────────────────────
    raw_json         = Column(Text, nullable=True)


class GeoKpiSummary(Base):
    """
    Pre-aggregated KPI summary. One row per (period, platform).
    platform='all' represents the cross-platform rollup.

    Recomputed from scratch by pipeline/aggregate.py on each run.
    avg_mention_order is kept for Tableau drill-down; not shown as a top card.

    KPI columns:
      brand_mention_rate   — brand_mentioned / total
      top_mention_rate     — top_mention / total
      citation_share       — has citation_domain / total
      accuracy_score       — accurate_brand_mentions / assessed_brand_mentions (nullable)
      competitive_gap      — brand_mention_rate - competitor_mention_rate
      avg_mention_order    — mean(mention_order) where brand_mentioned (Tableau use)
    """
    __tablename__ = "geo_kpi_summary"

    id           = Column(Integer, primary_key=True, autoincrement=True)
    computed_at  = Column(DateTime, default=datetime.utcnow)
    period_start = Column(String(10))
    period_end   = Column(String(10))
    platform     = Column(String(50))  # 'all' or specific platform

    # ── 5 KPI card values ──────────────────────────────────────────────────
    brand_mention_rate   = Column(Float)                 # 0.0 – 1.0
    top_mention_rate     = Column(Float)                 # 0.0 – 1.0
    citation_share       = Column(Float)                 # 0.0 – 1.0
    accuracy_score       = Column(Float, nullable=True)  # 0.0 – 1.0; null if no assessments
    competitive_gap      = Column(Float)                 # can be negative

    # ── Supporting metrics (kept for Tableau) ──────────────────────────────
    avg_mention_order    = Column(Float, nullable=True)  # mean position; lower = better

    # ── GEO Paper-based metrics (Aggarwal et al., KDD 2024) ────────────────
    position_adjusted_score    = Column(Float, nullable=True)
    # PAWC-inspired: avg of (1/log2(mention_order+1)) across brand mentions.
    # Normalised to [0,1]; higher = brand appears earlier on average.

    share_of_voice             = Column(Float, nullable=True)
    # brand_n / (brand_n + competitor_n); null when both are 0.
    # Direct equivalent of SoV formula used in industry GEO tooling.

    sentiment_score            = Column(Float, nullable=True)
    # Weighted sentiment among brand-mentioned rows:
    # (positive×1.0 + neutral×0.5 + negative×0.0) / brand_n

    subjective_impression_score = Column(Float, nullable=True)
    # Composite of 7 paper sub-metrics mapped to available CSV signals.
    # Mean of: relevance, influence, uniqueness, position, volume,
    #          click_likelihood, diversity  → each normalised to [0,1].

    total_observations   = Column(Integer)
    anomaly_flags        = Column(Text, nullable=True)   # JSON list
