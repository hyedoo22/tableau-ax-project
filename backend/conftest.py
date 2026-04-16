"""
Pytest session fixtures.

Uses an in-memory SQLite DB seeded with realistic KPI values.
Tests never touch the real data/geo_copilot.db file.

Seeded values (all platform):
  brand_mention_rate = 0.62   (62%)
  top_mention_rate   = 0.33   (33%)
  citation_share     = 0.45   (45%)
  accuracy_score     = 0.78   (78%)
  competitive_gap    = 0.20   (+20pp)
  total_observations = 80
  anomalies          = []
"""

import json
import pytest
from datetime import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

from app.main import app
from app.db import get_db
from app.models.orm import Base, GeoObservation, GeoKpiSummary

TEST_DB_URL = "sqlite:///:memory:"


@pytest.fixture(scope="session")
def db_engine():
    # StaticPool: all connections share the same in-memory SQLite DB.
    # Required so the TestClient (which opens its own connection) sees
    # the same tables and rows as the seeded_session fixture.
    engine = create_engine(
        TEST_DB_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def seeded_session(db_engine):
    Session = sessionmaker(bind=db_engine)
    db = Session()

    # ── Seed observations (10 rows, ChatGPT, variety of flags) ───────────
    for i in range(10):
        db.add(GeoObservation(
            ingested_at=datetime.utcnow(),
            source_file="test.csv",
            query_text="best GEO analytics tools",
            platform="ChatGPT",
            engine_version="gpt-4o",
            observation_date="2026-02-01",
            brand_mentioned=i < 7,           # 7/10 = 70% brand mention
            competitor_mentioned=i < 3,      # 3/10 = 30% competitor
            mention_order=1 if i < 2 else (2 if i < 7 else None),
            top_mention=i < 2,               # 2/10 = 20% top mention
            citation_domain="novamark.com" if i < 5 else None,  # 5/10 = 50%
            answer_summary="Test summary.",
            topic_category="ai_tools",
            content_type="recommendation",
            sentiment_tone="positive" if i < 7 else "neutral",
            accuracy_flag=True if i < 6 else (False if i < 7 else None),
            # rows 0-5: accurate (6), row 6: inaccurate (1), rows 7-9: not assessed
            # accuracy_score for brand mentions 0-6: 6 accurate / 7 assessed = 85.7%
        ))

    # ── Seed KPI summaries ─────────────────────────────────────────────────
    db.add(GeoKpiSummary(
        computed_at=datetime.utcnow(),
        period_start="2026-01-01",
        period_end="2026-04-10",
        platform="all",
        brand_mention_rate=0.62,
        top_mention_rate=0.33,
        citation_share=0.45,
        accuracy_score=0.78,
        competitive_gap=0.20,
        avg_mention_order=2.1,
        total_observations=80,
        anomaly_flags=json.dumps([]),
    ))
    db.add(GeoKpiSummary(
        computed_at=datetime.utcnow(),
        period_start="2026-01-01",
        period_end="2026-04-10",
        platform="ChatGPT",
        brand_mention_rate=0.68,
        top_mention_rate=0.38,
        citation_share=0.50,
        accuracy_score=0.82,
        competitive_gap=0.25,
        avg_mention_order=1.9,
        total_observations=28,
        anomaly_flags=json.dumps([]),
    ))
    db.add(GeoKpiSummary(
        computed_at=datetime.utcnow(),
        period_start="2026-01-01",
        period_end="2026-04-10",
        platform="Perplexity",
        brand_mention_rate=0.35,
        top_mention_rate=0.12,
        citation_share=0.40,
        accuracy_score=None,      # no assessments for this platform
        competitive_gap=-0.05,    # negative gap — anomaly
        avg_mention_order=3.1,
        total_observations=24,
        anomaly_flags=json.dumps([
            "brand_mention_rate_low",
            "competitive_gap_negative",
            "top_mention_rate_low",
        ]),
    ))

    db.commit()
    yield db
    db.close()


@pytest.fixture
def client(db_engine, seeded_session):
    Session = sessionmaker(bind=db_engine)

    def override_get_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
