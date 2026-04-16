"""
Pure unit tests for the aggregation logic in pipeline/aggregate.py.

Tests the _kpis() function directly — no database, no ORM, no fixtures.
Uses a minimal Obs mock that matches the GeoObservation field names used
by _kpis(). Adding new fields to GeoObservation does NOT break these tests.

Run from backend/ directory:
    pytest tests/test_aggregation.py -v
"""

import sys
from pathlib import Path
import pytest

# Make pipeline importable when running from backend/
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from pipeline.aggregate import _kpis


# ── Minimal observation mock ───────────────────────────────────────────────

class Obs:
    """
    Lightweight stand-in for GeoObservation.
    Only carries the fields that _kpis() reads.
    """
    def __init__(
        self,
        brand_mentioned:      bool       = False,
        competitor_mentioned: bool       = False,
        top_mention:          bool       = False,
        mention_order:        int | None = None,
        citation_domain:      str | None = None,
        accuracy_flag:        bool | None = None,
        observation_date:     str        = "2026-01-01",
    ):
        self.brand_mentioned      = brand_mentioned
        self.competitor_mentioned = competitor_mentioned
        self.top_mention          = top_mention
        self.mention_order        = mention_order
        self.citation_domain      = citation_domain
        self.accuracy_flag        = accuracy_flag
        self.observation_date     = observation_date


# ── Helper factories ───────────────────────────────────────────────────────

def _brand(top=False, order=2, accurate=True, cited=False):
    """Create a brand-mentioned observation."""
    return Obs(
        brand_mentioned=True,
        top_mention=top,
        mention_order=1 if top else order,
        accuracy_flag=accurate,
        citation_domain="novamark.com" if cited else None,
    )

def _nobrand(competitor=False, cited=False):
    """Create a non-brand observation."""
    return Obs(
        brand_mentioned=False,
        competitor_mentioned=competitor,
        citation_domain="g2.com" if cited else None,
    )


# ── Edge cases ────────────────────────────────────────────────────────────

def test_empty_returns_none():
    assert _kpis([]) is None


def test_single_row():
    result = _kpis([_brand()])
    assert result is not None
    assert result["total_observations"] == 1


# ── Brand Mention Rate ────────────────────────────────────────────────────
# Formula: brand_mentioned / total

def test_brand_mention_rate_all_mentioned():
    rows = [_brand() for _ in range(5)]
    r = _kpis(rows)
    assert r["brand_mention_rate"] == pytest.approx(1.0)


def test_brand_mention_rate_none_mentioned():
    rows = [_nobrand() for _ in range(5)]
    r = _kpis(rows)
    assert r["brand_mention_rate"] == pytest.approx(0.0)


def test_brand_mention_rate_60_percent():
    # 6 brand + 4 non-brand = 60%
    rows = [_brand()] * 6 + [_nobrand()] * 4
    r = _kpis(rows)
    assert r["brand_mention_rate"] == pytest.approx(0.60)


def test_brand_mention_rate_rounded_to_4dp():
    # 2 of 3 = 0.6667
    rows = [_brand(), _brand(), _nobrand()]
    r = _kpis(rows)
    assert r["brand_mention_rate"] == pytest.approx(round(2/3, 4))


# ── Top Mention Rate ──────────────────────────────────────────────────────
# Formula: top_mention / total

def test_top_mention_rate_all_top():
    rows = [_brand(top=True)] * 4
    r = _kpis(rows)
    assert r["top_mention_rate"] == pytest.approx(1.0)


def test_top_mention_rate_none_top():
    rows = [_brand(top=False)] * 4
    r = _kpis(rows)
    assert r["top_mention_rate"] == pytest.approx(0.0)


def test_top_mention_rate_25_percent():
    # 1 top-mention out of 4
    rows = [_brand(top=True)] + [_brand(top=False)] * 3
    r = _kpis(rows)
    assert r["top_mention_rate"] == pytest.approx(0.25)


def test_top_mention_rate_independent_of_brand_mention():
    # top_mention can only be True when brand_mentioned — but non-brand rows
    # still count in the denominator
    rows = [_brand(top=True)] + [_nobrand()] * 3
    r = _kpis(rows)
    assert r["top_mention_rate"] == pytest.approx(0.25)


# ── Citation Share ────────────────────────────────────────────────────────
# Formula: citation_domain IS NOT NULL / total

def test_citation_share_all_cited():
    rows = [_brand(cited=True)] * 5
    r = _kpis(rows)
    assert r["citation_share"] == pytest.approx(1.0)


def test_citation_share_none_cited():
    rows = [_brand(cited=False)] * 5
    r = _kpis(rows)
    assert r["citation_share"] == pytest.approx(0.0)


def test_citation_share_mixed():
    # 3 with citation, 7 without = 30%
    rows = [_brand(cited=True)] * 3 + [_nobrand()] * 7
    r = _kpis(rows)
    assert r["citation_share"] == pytest.approx(0.30)


def test_citation_share_from_non_brand_rows_too():
    # Citations can come from non-brand rows — Citation Share is not
    # restricted to brand-mentioned observations
    rows = [_brand(cited=False)] * 2 + [_nobrand(cited=True)] * 2
    r = _kpis(rows)
    assert r["citation_share"] == pytest.approx(0.50)


# ── Accuracy Score ────────────────────────────────────────────────────────
# Formula: accurate_brand_mentions / assessed_brand_mentions
# Only counted when brand_mentioned=True AND accuracy_flag IS NOT NULL

def test_accuracy_score_all_accurate():
    rows = [_brand(accurate=True)] * 5
    r = _kpis(rows)
    assert r["accuracy_score"] == pytest.approx(1.0)


def test_accuracy_score_none_accurate():
    rows = [_brand(accurate=False)] * 5
    r = _kpis(rows)
    assert r["accuracy_score"] == pytest.approx(0.0)


def test_accuracy_score_mixed_80_percent():
    # 4 accurate, 1 inaccurate = 80%
    rows = [_brand(accurate=True)] * 4 + [_brand(accurate=False)]
    r = _kpis(rows)
    assert r["accuracy_score"] == pytest.approx(0.80)


def test_accuracy_score_null_when_no_assessments():
    """accuracy_flag=None means not assessed — must not count toward score."""
    rows = [Obs(brand_mentioned=True, accuracy_flag=None)] * 5
    r = _kpis(rows)
    assert r["accuracy_score"] is None


def test_accuracy_score_excludes_unbranded_rows():
    """Non-brand rows with accuracy_flag set should NOT count."""
    rows = [
        Obs(brand_mentioned=True,  accuracy_flag=True),   # counted: accurate
        Obs(brand_mentioned=False, accuracy_flag=False),  # NOT counted
        Obs(brand_mentioned=False, accuracy_flag=True),   # NOT counted
    ]
    r = _kpis(rows)
    # Only 1 assessed brand observation, 1 accurate → 100%
    assert r["accuracy_score"] == pytest.approx(1.0)


def test_accuracy_score_excludes_unassessed_brand_rows():
    """Brand rows with accuracy_flag=None should not count in denominator."""
    rows = [
        Obs(brand_mentioned=True, accuracy_flag=True),   # assessed, accurate
        Obs(brand_mentioned=True, accuracy_flag=None),   # not assessed — excluded
        Obs(brand_mentioned=True, accuracy_flag=None),   # not assessed — excluded
    ]
    r = _kpis(rows)
    # Only 1 in denominator → 100%
    assert r["accuracy_score"] == pytest.approx(1.0)


def test_accuracy_score_returns_none_if_all_brand_unassessed():
    rows = [
        Obs(brand_mentioned=True, accuracy_flag=None),
        Obs(brand_mentioned=True, accuracy_flag=None),
    ]
    r = _kpis(rows)
    assert r["accuracy_score"] is None


# ── Competitive Gap ───────────────────────────────────────────────────────
# Formula: brand_mention_rate - competitor_mention_rate

def test_competitive_gap_positive():
    rows = [
        _brand(),        # brand=True, competitor=False
        _brand(),
        _nobrand(competitor=True),   # brand=False, competitor=True
    ]
    # brand_rate = 2/3, competitor_rate = 1/3, gap = 1/3
    r = _kpis(rows)
    assert r["competitive_gap"] == pytest.approx(round(1/3, 4))


def test_competitive_gap_negative():
    rows = [
        _brand(),
        _nobrand(competitor=True),
        _nobrand(competitor=True),
    ]
    # brand_rate = 1/3, competitor_rate = 2/3, gap = -1/3
    r = _kpis(rows)
    assert r["competitive_gap"] < 0


def test_competitive_gap_zero():
    rows = [
        Obs(brand_mentioned=True,  competitor_mentioned=True),
        Obs(brand_mentioned=False, competitor_mentioned=False),
    ]
    # brand_rate = 0.5, competitor_rate = 0.5, gap = 0
    r = _kpis(rows)
    assert r["competitive_gap"] == pytest.approx(0.0)


def test_competitive_gap_brand_monopoly():
    rows = [Obs(brand_mentioned=True, competitor_mentioned=False)] * 5
    r = _kpis(rows)
    assert r["competitive_gap"] == pytest.approx(1.0)  # 100% - 0%


# ── Anomaly detection ─────────────────────────────────────────────────────

def test_no_anomalies_when_healthy():
    rows = (
        [_brand(top=True)] * 3         # 30% top → above 15% threshold
        + [_brand(top=False)] * 3      # 60% brand → above 40% threshold
        + [_nobrand(competitor=True)]  # 10% competitor → gap = +50pp
        + [_nobrand()] * 3
    )
    r = _kpis(rows)
    flags = __import__("json").loads(r["anomaly_flags"])
    assert "brand_mention_rate_low"  not in flags
    assert "competitive_gap_negative" not in flags
    assert "top_mention_rate_low"    not in flags


def test_anomaly_brand_mention_rate_low():
    # 3/10 = 30% brand mention — below 40% threshold
    rows = [_brand()] * 3 + [_nobrand()] * 7
    r = _kpis(rows)
    flags = __import__("json").loads(r["anomaly_flags"])
    assert "brand_mention_rate_low" in flags


def test_anomaly_competitive_gap_negative():
    rows = [
        _brand(),
        _nobrand(competitor=True),
        _nobrand(competitor=True),
    ]
    r = _kpis(rows)
    flags = __import__("json").loads(r["anomaly_flags"])
    assert "competitive_gap_negative" in flags


def test_anomaly_top_mention_rate_low():
    # 1/10 = 10% top mention — below 15% threshold
    rows = [_brand(top=True)] + [_brand(top=False)] * 9
    r = _kpis(rows)
    flags = __import__("json").loads(r["anomaly_flags"])
    assert "top_mention_rate_low" in flags


def test_anomaly_accuracy_score_low():
    # 2 accurate / 5 assessed = 40% — below 60% threshold
    rows = [_brand(accurate=True)] * 2 + [_brand(accurate=False)] * 3
    r = _kpis(rows)
    flags = __import__("json").loads(r["anomaly_flags"])
    assert "accuracy_score_low" in flags


def test_no_accuracy_anomaly_when_not_assessed():
    """accuracy_score=None should NOT trigger accuracy_score_low."""
    rows = [Obs(brand_mentioned=True, accuracy_flag=None)] * 5
    r = _kpis(rows)
    flags = __import__("json").loads(r["anomaly_flags"])
    assert "accuracy_score_low" not in flags


# ── Avg mention order ─────────────────────────────────────────────────────

def test_avg_mention_order_calculation():
    rows = [
        Obs(brand_mentioned=True, mention_order=1),
        Obs(brand_mentioned=True, mention_order=3),
        Obs(brand_mentioned=True, mention_order=2),
    ]
    r = _kpis(rows)
    assert r["avg_mention_order"] == pytest.approx(2.0)


def test_avg_mention_order_null_when_no_brand_mentions():
    rows = [_nobrand()] * 4
    r = _kpis(rows)
    assert r["avg_mention_order"] is None


def test_avg_mention_order_excludes_unmentioned():
    """mention_order=None rows (brand not mentioned) must not count."""
    rows = [
        Obs(brand_mentioned=True,  mention_order=2),
        Obs(brand_mentioned=False, mention_order=None),  # not mentioned
    ]
    r = _kpis(rows)
    assert r["avg_mention_order"] == pytest.approx(2.0)


# ── Total observations ────────────────────────────────────────────────────

def test_total_observations_count():
    rows = [_brand()] * 3 + [_nobrand()] * 7
    r = _kpis(rows)
    assert r["total_observations"] == 10


# ── Realistic scenario ────────────────────────────────────────────────────

def test_realistic_80_row_scenario():
    """
    Approximate the expected output for 80 seed observations.
    Values match the conftest fixture to ensure the pipeline + API are aligned.
    """
    import random
    random.seed(42)
    rows = []
    for _ in range(80):
        bm  = random.random() < 0.62
        cm  = random.random() < 0.42
        top = bm and random.random() < 0.33 / 0.62  # conditional on brand mention
        ord_ = 1 if top else (random.randint(2, 5) if bm else None)
        acc  = (random.random() < 0.78) if bm else None
        cit  = "novamark.com" if random.random() < 0.45 else None
        rows.append(Obs(
            brand_mentioned=bm,
            competitor_mentioned=cm,
            top_mention=top,
            mention_order=ord_,
            citation_domain=cit,
            accuracy_flag=acc,
        ))

    r = _kpis(rows)
    assert r is not None
    assert 0.0 <= r["brand_mention_rate"]  <= 1.0
    assert 0.0 <= r["top_mention_rate"]    <= 1.0
    assert 0.0 <= r["citation_share"]      <= 1.0
    assert r["accuracy_score"] is None or 0.0 <= r["accuracy_score"] <= 1.0
    assert r["total_observations"] == 80
