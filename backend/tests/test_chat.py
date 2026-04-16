"""Tests for POST /api/chat and POST /api/chat/context."""


def test_chat_returns_answer(client):
    r = client.post("/api/chat", json={"question": "What is my brand mention rate?"})
    assert r.status_code == 200
    data = r.json()
    assert "answer" in data
    assert len(data["answer"]) > 10


def test_chat_includes_follow_ups(client):
    r = client.post("/api/chat", json={"question": "Give me a summary"})
    data = r.json()
    assert isinstance(data["suggested_follow_ups"], list)


def test_chat_grounded_on_populated(client):
    r = client.post("/api/chat", json={"question": "brand mention rate"})
    data = r.json()
    assert len(data["grounded_on"]) > 0


def test_chat_context_assembly(client):
    r = client.post("/api/chat/context", json={"platform": "all"})
    assert r.status_code == 200
    data = r.json()
    assert "kpi_snapshot" in data
    assert "platform" in data
    assert "anomalies" in data
    assert "recommended_actions" in data


def test_chat_context_with_kpi_selection(client):
    r = client.post("/api/chat/context", json={
        "platform": "ChatGPT",
        "selected_kpi": "brand_mention_rate",
        "active_filters": [{"field": "Platform", "value": "ChatGPT"}],
    })
    assert r.status_code == 200
    data = r.json()
    assert data["selected_kpi"] == "brand_mention_rate"
    assert data["platform"] == "ChatGPT"


def test_chat_with_prebuilt_context(client):
    ctx = {
        "selected_kpi": "competitive_gap",
        "kpi_snapshot": {"brand_mention_rate": 0.62, "competitive_gap": 0.20,
                          "top_mention_rate": 0.33, "citation_share": 0.45,
                          "avg_mention_order": 2.1, "total_observations": 80},
        "active_filters": [],
        "platform": "all",
        "period": "2026-01-01 → 2026-04-10",
        "summary_metrics": {},
        "anomalies": [],
        "recommended_actions": [],
    }
    r = client.post("/api/chat", json={
        "question": "What is the competitive gap?",
        "context": ctx,
    })
    assert r.status_code == 200
    assert "competitive" in r.json()["answer"].lower()


def test_chat_question_too_long(client):
    r = client.post("/api/chat", json={"question": "x" * 501})
    assert r.status_code == 422
