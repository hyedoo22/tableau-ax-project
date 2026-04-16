"""
API-level tests for GET /api/kpis and GET /api/dashboard-context.

These tests use an in-memory DB with seeded KPI summaries (see conftest.py).
They validate the response schema, business rules, and edge cases.
"""

import pytest

EXPECTED_KPI_IDS = {
    "brand_mention_rate",
    "top_mention_rate",
    "citation_share",
    "accuracy_score",
    "competitive_gap",
}


# ── Health ────────────────────────────────────────────────────────────────

def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


# ── KPI response shape ────────────────────────────────────────────────────

def test_kpis_returns_five_cards(client):
    r = client.get("/api/kpis")
    assert r.status_code == 200
    assert len(r.json()["kpis"]) == 5


def test_kpis_returns_correct_ids(client):
    r = client.get("/api/kpis")
    ids = {c["id"] for c in r.json()["kpis"]}
    assert ids == EXPECTED_KPI_IDS


def test_kpis_response_envelope(client):
    r = client.get("/api/kpis")
    data = r.json()
    required = {"kpis", "platform", "period_start", "period_end",
                "total_observations", "last_updated", "anomalies"}
    assert required <= data.keys()


def test_kpi_card_schema(client):
    r = client.get("/api/kpis")
    for card in r.json()["kpis"]:
        assert "id"          in card
        assert "label"       in card
        assert "value"       in card
        assert "formatted"   in card
        assert "unit"        in card
        assert "trend"       in card
        assert "description" in card


# ── Value correctness ─────────────────────────────────────────────────────

def test_brand_mention_rate_in_range(client):
    cards = {c["id"]: c for c in client.get("/api/kpis").json()["kpis"]}
    assert 0.0 <= cards["brand_mention_rate"]["value"] <= 1.0


def test_top_mention_rate_in_range(client):
    cards = {c["id"]: c for c in client.get("/api/kpis").json()["kpis"]}
    assert 0.0 <= cards["top_mention_rate"]["value"] <= 1.0


def test_citation_share_in_range(client):
    cards = {c["id"]: c for c in client.get("/api/kpis").json()["kpis"]}
    assert 0.0 <= cards["citation_share"]["value"] <= 1.0


def test_accuracy_score_present(client):
    cards = {c["id"]: c for c in client.get("/api/kpis").json()["kpis"]}
    acc = cards["accuracy_score"]
    # Seeded as 0.78 → value should be 0.78, formatted "78.0%"
    assert acc["value"] == pytest.approx(0.78, abs=1e-3)
    assert acc["formatted"] == "78.0%"


def test_competitive_gap_formatted_with_sign(client):
    cards = {c["id"]: c for c in client.get("/api/kpis").json()["kpis"]}
    fmt = cards["competitive_gap"]["formatted"]
    # Should include explicit +/- sign: "+20.0%"
    assert "+" in fmt or "-" in fmt


def test_kpis_seeded_values(client):
    """Verify the exact seeded values come through correctly."""
    data  = client.get("/api/kpis").json()
    cards = {c["id"]: c for c in data["kpis"]}
    assert data["total_observations"] == 80
    assert cards["brand_mention_rate"]["value"] == pytest.approx(0.62, abs=1e-3)
    assert cards["top_mention_rate"]["value"]   == pytest.approx(0.33, abs=1e-3)
    assert cards["citation_share"]["value"]     == pytest.approx(0.45, abs=1e-3)
    assert cards["competitive_gap"]["value"]    == pytest.approx(0.20, abs=1e-3)


# ── Platform filtering ────────────────────────────────────────────────────

def test_kpis_chatgpt_platform(client):
    r = client.get("/api/kpis?platform=ChatGPT")
    assert r.status_code == 200
    data = r.json()
    assert data["platform"] == "ChatGPT"
    assert data["total_observations"] == 28


def test_kpis_invalid_platform_returns_422(client):
    r = client.get("/api/kpis?platform=GPT-99")
    assert r.status_code == 422


def test_kpis_perplexity_has_anomalies(client):
    """Perplexity fixture has negative competitive gap — should flag anomalies."""
    r = client.get("/api/kpis?platform=Perplexity")
    assert r.status_code == 200
    data = r.json()
    assert "competitive_gap_negative" in data["anomalies"]
    assert "brand_mention_rate_low"   in data["anomalies"]


def test_kpis_accuracy_score_null_when_no_assessments(client):
    """Perplexity fixture has accuracy_score=None — card should show 'N/A'."""
    r = client.get("/api/kpis?platform=Perplexity")
    cards = {c["id"]: c for c in r.json()["kpis"]}
    assert cards["accuracy_score"]["formatted"] == "N/A"
    assert cards["accuracy_score"]["value"] == 0.0   # default when null


# ── Dashboard context ─────────────────────────────────────────────────────

def test_dashboard_context_shape(client):
    r = client.get("/api/dashboard-context")
    assert r.status_code == 200
    data = r.json()
    assert "active_filters"    in data
    assert "selected_platform" in data
    assert "selected_period"   in data
    assert isinstance(data["active_filters"], list)


def test_dashboard_context_platform_echo(client):
    r = client.get("/api/dashboard-context?platform=Gemini")
    assert r.json()["selected_platform"] == "Gemini"


def test_dashboard_context_all_platform_is_none(client):
    r = client.get("/api/dashboard-context?platform=all")
    assert r.json()["selected_platform"] is None
