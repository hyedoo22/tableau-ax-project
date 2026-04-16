"""
Integration tests for the AI context orchestration layer.

Tests cover:
  - context_assembler: AiContext structure, trend_deltas, platform_comparison,
    kpi_narratives, evidence_level, recommended actions
  - prompt_builder: system prompt output contains expected sections
  - llm_service (mock mode): response structure, grounding, scenario routing
  - /api/chat/context endpoint
  - /api/chat endpoint (mock mode)

All tests use the in-memory SQLite DB seeded in conftest.py.
No real LLM calls are made.
"""

import json
import pytest
from sqlalchemy.orm import Session
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.orm import Base, GeoKpiSummary
from app.models.schemas import ChatContextRequest, DashboardFilter, AiContext
from app.services.context_assembler import assemble_context
from app.services.prompt_builder import build_system_prompt, build_context_block
from app.services.llm_service import generate_answer


# ── Context assembler ─────────────────────────────────────────────────────────

class TestContextAssembler:

    def test_all_platform_returns_full_evidence(self, seeded_session):
        req = ChatContextRequest(platform="all")
        ctx = assemble_context(seeded_session, req)
        assert ctx.evidence_level == "full"
        assert ctx.platform == "all"

    def test_kpi_snapshot_has_all_five_kpis(self, seeded_session):
        req = ChatContextRequest(platform="all")
        ctx = assemble_context(seeded_session, req)
        for kpi_id in ("brand_mention_rate", "top_mention_rate",
                       "citation_share", "accuracy_score", "competitive_gap"):
            assert kpi_id in ctx.kpi_snapshot

    def test_kpi_values_match_seed(self, seeded_session):
        req = ChatContextRequest(platform="all")
        ctx = assemble_context(seeded_session, req)
        assert ctx.kpi_snapshot["brand_mention_rate"] == pytest.approx(0.62)
        assert ctx.kpi_snapshot["competitive_gap"]    == pytest.approx(0.20)
        assert ctx.kpi_snapshot["accuracy_score"]     == pytest.approx(0.78)

    def test_no_trend_deltas_for_all_platform(self, seeded_session):
        """trend_deltas only computed when a specific platform is selected."""
        req = ChatContextRequest(platform="all")
        ctx = assemble_context(seeded_session, req)
        assert ctx.trend_deltas == {}

    def test_trend_deltas_computed_for_specific_platform(self, seeded_session):
        req = ChatContextRequest(platform="ChatGPT")
        ctx = assemble_context(seeded_session, req)
        # ChatGPT BMR=0.68, baseline BMR=0.62 → delta=+0.06
        assert "brand_mention_rate" in ctx.trend_deltas
        assert ctx.trend_deltas["brand_mention_rate"] == pytest.approx(0.06, abs=0.001)

    def test_trend_delta_negative_for_underperforming_platform(self, seeded_session):
        req = ChatContextRequest(platform="Perplexity")
        ctx = assemble_context(seeded_session, req)
        # Perplexity BMR=0.35, baseline BMR=0.62 → delta=-0.27
        assert ctx.trend_deltas["brand_mention_rate"] < 0

    def test_platform_comparison_includes_all_seeded_platforms(self, seeded_session):
        req = ChatContextRequest(platform="all")
        ctx = assemble_context(seeded_session, req)
        assert "all"        in ctx.platform_comparison
        assert "ChatGPT"    in ctx.platform_comparison
        assert "Perplexity" in ctx.platform_comparison

    def test_platform_comparison_values_are_numeric(self, seeded_session):
        req = ChatContextRequest(platform="ChatGPT")
        ctx = assemble_context(seeded_session, req)
        chatgpt_snap = ctx.platform_comparison.get("ChatGPT", {})
        assert chatgpt_snap.get("brand_mention_rate") == pytest.approx(0.68)

    def test_kpi_narratives_generated_for_all_kpis(self, seeded_session):
        req = ChatContextRequest(platform="all")
        ctx = assemble_context(seeded_session, req)
        for kpi_id in ("brand_mention_rate", "top_mention_rate",
                       "citation_share", "competitive_gap"):
            assert kpi_id in ctx.kpi_narratives
            narr = ctx.kpi_narratives[kpi_id]
            assert narr["value_str"]
            assert narr["status"] in ("healthy", "below_target", "warning", "no_data")
            assert narr["insight"]

    def test_healthy_kpi_narrative_status(self, seeded_session):
        """brand_mention_rate=0.62 is above the 0.60 healthy threshold."""
        req = ChatContextRequest(platform="all")
        ctx = assemble_context(seeded_session, req)
        assert ctx.kpi_narratives["brand_mention_rate"]["status"] == "healthy"

    def test_warning_kpi_narrative_status(self, seeded_session):
        """Perplexity brand_mention_rate=0.35 is below the 0.40 warning threshold."""
        req = ChatContextRequest(platform="Perplexity")
        ctx = assemble_context(seeded_session, req)
        assert ctx.kpi_narratives["brand_mention_rate"]["status"] == "warning"

    def test_accuracy_score_none_produces_no_data_narrative(self, seeded_session):
        """Perplexity has accuracy_score=None — narrative status must be 'no_data'."""
        req = ChatContextRequest(platform="Perplexity")
        ctx = assemble_context(seeded_session, req)
        assert ctx.kpi_narratives["accuracy_score"]["status"] == "no_data"
        assert ctx.kpi_narratives["accuracy_score"]["value_str"] == "N/A"

    def test_anomalies_loaded_from_db(self, seeded_session):
        req = ChatContextRequest(platform="Perplexity")
        ctx = assemble_context(seeded_session, req)
        assert "brand_mention_rate_low"    in ctx.anomalies
        assert "competitive_gap_negative"  in ctx.anomalies
        assert "top_mention_rate_low"      in ctx.anomalies

    def test_no_anomalies_for_healthy_platform(self, seeded_session):
        req = ChatContextRequest(platform="ChatGPT")
        ctx = assemble_context(seeded_session, req)
        assert ctx.anomalies == []

    def test_recommended_actions_generated_for_anomalies(self, seeded_session):
        req = ChatContextRequest(platform="Perplexity")
        ctx = assemble_context(seeded_session, req)
        assert len(ctx.recommended_actions) == 3
        # Actions should embed the actual KPI value (e.g. "35.0%")
        combined = " ".join(ctx.recommended_actions)
        assert "35.0" in combined   # brand_mention_rate = 35%

    def test_no_actions_when_no_anomalies(self, seeded_session):
        req = ChatContextRequest(platform="ChatGPT")
        ctx = assemble_context(seeded_session, req)
        assert ctx.recommended_actions == []

    def test_no_data_returns_evidence_level_none(self, seeded_session):
        req = ChatContextRequest(platform="NonExistentPlatform")
        ctx = assemble_context(seeded_session, req)
        assert ctx.evidence_level == "none"
        assert ctx.kpi_snapshot == {}

    def test_selected_kpi_passed_through(self, seeded_session):
        req = ChatContextRequest(platform="all", selected_kpi="brand_mention_rate")
        ctx = assemble_context(seeded_session, req)
        assert ctx.selected_kpi == "brand_mention_rate"

    def test_active_filters_passed_through(self, seeded_session):
        filters = [DashboardFilter(field="Topic", value="AI Tools")]
        req = ChatContextRequest(platform="all", active_filters=filters)
        ctx = assemble_context(seeded_session, req)
        assert len(ctx.active_filters) == 1
        assert ctx.active_filters[0].field == "Topic"

    def test_delta_str_included_in_narrative_for_platform_scope(self, seeded_session):
        req = ChatContextRequest(platform="ChatGPT")
        ctx = assemble_context(seeded_session, req)
        narr = ctx.kpi_narratives.get("brand_mention_rate", {})
        assert narr.get("delta_str") is not None
        assert "pp" in narr["delta_str"]

    def test_delta_str_none_for_all_scope(self, seeded_session):
        req = ChatContextRequest(platform="all")
        ctx = assemble_context(seeded_session, req)
        narr = ctx.kpi_narratives.get("brand_mention_rate", {})
        assert narr.get("delta_str") is None


# ── Prompt builder ────────────────────────────────────────────────────────────

class TestPromptBuilder:

    def _ctx(self, seeded_session, platform="all", selected_kpi=None) -> AiContext:
        req = ChatContextRequest(platform=platform, selected_kpi=selected_kpi)
        return assemble_context(seeded_session, req)

    def test_system_prompt_contains_role_block(self, seeded_session):
        ctx = self._ctx(seeded_session)
        prompt = build_system_prompt(ctx)
        assert "GEO (Generative Engine Optimization)" in prompt

    def test_system_prompt_contains_grounding_rules(self, seeded_session):
        ctx = self._ctx(seeded_session)
        prompt = build_system_prompt(ctx)
        assert "STRICT GROUNDING RULES" in prompt

    def test_system_prompt_contains_output_format(self, seeded_session):
        ctx = self._ctx(seeded_session)
        prompt = build_system_prompt(ctx)
        assert "OUTPUT FORMAT" in prompt
        assert '"answer"' in prompt
        assert '"grounded_on"' in prompt
        assert '"suggested_follow_ups"' in prompt

    def test_context_block_contains_platform(self, seeded_session):
        ctx = self._ctx(seeded_session, platform="ChatGPT")
        block = build_context_block(ctx)
        assert "ChatGPT" in block

    def test_context_block_contains_kpi_values(self, seeded_session):
        ctx = self._ctx(seeded_session)
        block = build_context_block(ctx)
        assert "brand_mention_rate" in block
        assert "competitive_gap"    in block

    def test_context_block_contains_anomaly_section(self, seeded_session):
        ctx = self._ctx(seeded_session, platform="Perplexity")
        block = build_context_block(ctx)
        assert "DETECTED ANOMALIES" in block
        assert "brand_mention_rate_low" in block

    def test_context_block_shows_no_anomalies_when_healthy(self, seeded_session):
        ctx = self._ctx(seeded_session, platform="ChatGPT")
        block = build_context_block(ctx)
        assert "none — all KPIs within expected ranges" in block

    def test_context_block_contains_platform_comparison(self, seeded_session):
        ctx = self._ctx(seeded_session, platform="ChatGPT")
        block = build_context_block(ctx)
        assert "PLATFORM COMPARISON" in block
        assert "Perplexity" in block

    def test_context_block_contains_trend_deltas_for_platform(self, seeded_session):
        ctx = self._ctx(seeded_session, platform="ChatGPT")
        block = build_context_block(ctx)
        assert "TREND DELTAS" in block

    def test_context_block_no_trend_deltas_for_all(self, seeded_session):
        ctx = self._ctx(seeded_session, platform="all")
        block = build_context_block(ctx)
        assert "TREND DELTAS" not in block

    def test_context_block_contains_selected_kpi(self, seeded_session):
        ctx = self._ctx(seeded_session, selected_kpi="competitive_gap")
        block = build_context_block(ctx)
        assert "competitive_gap" in block

    def test_context_block_evidence_level_shown(self, seeded_session):
        ctx = self._ctx(seeded_session)
        block = build_context_block(ctx)
        assert "full" in block


# ── Mock LLM service ──────────────────────────────────────────────────────────

class TestMockLlmService:

    def _ctx(self, seeded_session, platform="all") -> AiContext:
        req = ChatContextRequest(platform=platform)
        return assemble_context(seeded_session, req)

    def _answer(self, seeded_session, question, platform="all") -> dict:
        ctx = self._ctx(seeded_session, platform)
        return generate_answer(question, ctx)

    def test_response_has_required_keys(self, seeded_session):
        r = self._answer(seeded_session, "What is the brand mention rate?")
        assert "answer" in r
        assert "grounded_on" in r
        assert "suggested_follow_ups" in r

    def test_brand_mention_rate_answer_contains_value(self, seeded_session):
        r = self._answer(seeded_session, "What is the brand mention rate?")
        assert "62.0" in r["answer"] or "62" in r["answer"]

    def test_brand_mention_rate_grounded_correctly(self, seeded_session):
        r = self._answer(seeded_session, "brand mention rate")
        assert "brand_mention_rate" in r["grounded_on"]

    def test_competitive_gap_answer_contains_value(self, seeded_session):
        r = self._answer(seeded_session, "What is the competitive gap?")
        assert "+20" in r["answer"] or "20.0" in r["answer"]

    def test_accuracy_score_answer_contains_value(self, seeded_session):
        r = self._answer(seeded_session, "What is the accuracy score?")
        assert "78" in r["answer"]

    def test_accuracy_score_none_returns_na(self, seeded_session):
        r = self._answer(seeded_session, "accuracy score", platform="Perplexity")
        assert "N/A" in r["answer"]

    def test_anomaly_answer_for_perplexity_lists_flags(self, seeded_session):
        r = self._answer(seeded_session, "Are there any anomalies?", platform="Perplexity")
        assert "brand_mention_rate_low" in r["answer"]
        assert "competitive_gap_negative" in r["answer"]

    def test_no_anomaly_answer_for_healthy_platform(self, seeded_session):
        r = self._answer(seeded_session, "Any alerts?", platform="ChatGPT")
        assert "No anomalies" in r["answer"] or "no anomalies" in r["answer"].lower()

    def test_summary_answer_includes_all_kpis(self, seeded_session):
        r = self._answer(seeded_session, "Give me a full GEO summary")
        answer = r["answer"]
        assert "Brand Mention Rate" in answer
        assert "Top Mention Rate"   in answer
        assert "Competitive Gap"    in answer
        assert "Citation Share"     in answer

    def test_recommended_actions_answer_for_perplexity(self, seeded_session):
        r = self._answer(seeded_session, "What actions should I take?", platform="Perplexity")
        assert len(r["answer"]) > 50
        assert "brand_mention_rate" in r["grounded_on"] or "anomaly_flags" in r["grounded_on"]

    def test_platform_comparison_answer(self, seeded_session):
        r = self._answer(seeded_session, "Compare all platforms")
        assert "ChatGPT"    in r["answer"]
        assert "Perplexity" in r["answer"]
        assert "brand_mention_rate" in r["grounded_on"]

    def test_no_data_returns_pipeline_instruction(self, seeded_session):
        req = ChatContextRequest(platform="NonExistentPlatform")
        ctx = assemble_context(seeded_session, req)
        r = generate_answer("What is the brand mention rate?", ctx)
        assert "pipeline" in r["answer"].lower() or "no" in r["answer"].lower()

    def test_partial_evidence_prefix_in_answer(self, seeded_session):
        """When evidence_level='partial', answers should warn about limited data."""
        # Manually build a partial context
        req = ChatContextRequest(platform="all")
        ctx = assemble_context(seeded_session, req)
        ctx_partial = ctx.model_copy(update={"evidence_level": "partial",
                                             "kpi_snapshot": {**ctx.kpi_snapshot,
                                                              "total_observations": 5}})
        r = generate_answer("brand mention rate", ctx_partial)
        assert "limited" in r["answer"].lower() or "caution" in r["answer"].lower()

    def test_trend_delta_phrase_in_chatgpt_answer(self, seeded_session):
        """Platform-scoped answers should mention the delta vs. baseline."""
        r = self._answer(seeded_session, "What is the brand mention rate?", platform="ChatGPT")
        # Delta is +0.06 → "+6.0pp vs. all-platform baseline"
        assert "pp" in r["answer"]

    def test_follow_ups_are_three_items(self, seeded_session):
        r = self._answer(seeded_session, "What is the competitive gap?")
        assert len(r["suggested_follow_ups"]) == 3

    def test_citation_share_answer_cites_count(self, seeded_session):
        r = self._answer(seeded_session, "Tell me about citation share")
        assert "45" in r["answer"] or "citation" in r["answer"].lower()


# ── API endpoint integration tests ────────────────────────────────────────────

class TestChatEndpoints:

    def test_chat_context_endpoint_returns_200(self, client):
        resp = client.post("/api/chat/context", json={"platform": "all"})
        assert resp.status_code == 200

    def test_chat_context_has_kpi_snapshot(self, client):
        resp = client.post("/api/chat/context", json={"platform": "all"})
        data = resp.json()
        assert "kpi_snapshot" in data
        assert data["kpi_snapshot"]["brand_mention_rate"] == pytest.approx(0.62)

    def test_chat_context_has_new_fields(self, client):
        resp = client.post("/api/chat/context", json={"platform": "all"})
        data = resp.json()
        assert "kpi_narratives"      in data
        assert "trend_deltas"        in data
        assert "platform_comparison" in data
        assert "evidence_level"      in data

    def test_chat_context_evidence_level_full(self, client):
        resp = client.post("/api/chat/context", json={"platform": "all"})
        assert resp.json()["evidence_level"] == "full"

    def test_chat_context_perplexity_has_anomalies(self, client):
        resp = client.post("/api/chat/context", json={"platform": "Perplexity"})
        data = resp.json()
        assert "brand_mention_rate_low" in data["anomalies"]

    def test_chat_context_chatgpt_has_trend_deltas(self, client):
        resp = client.post("/api/chat/context", json={"platform": "ChatGPT"})
        data = resp.json()
        assert "brand_mention_rate" in data["trend_deltas"]

    def test_chat_context_with_selected_kpi(self, client):
        resp = client.post("/api/chat/context", json={
            "platform": "all",
            "selected_kpi": "competitive_gap",
        })
        assert resp.json()["selected_kpi"] == "competitive_gap"

    def test_chat_context_with_active_filters(self, client):
        resp = client.post("/api/chat/context", json={
            "platform": "all",
            "active_filters": [{"field": "Topic", "value": "AI Tools"}],
        })
        data = resp.json()
        assert data["active_filters"][0]["field"] == "Topic"

    def test_chat_endpoint_returns_200(self, client):
        resp = client.post("/api/chat", json={"question": "What is the brand mention rate?"})
        assert resp.status_code == 200

    def test_chat_endpoint_answer_not_empty(self, client):
        resp = client.post("/api/chat", json={"question": "Give me a GEO summary"})
        data = resp.json()
        assert len(data["answer"]) > 20

    def test_chat_endpoint_with_preassembled_context(self, client):
        # First, get context
        ctx_resp = client.post("/api/chat/context", json={"platform": "ChatGPT"})
        ctx = ctx_resp.json()

        # Then ask with the context attached
        resp = client.post("/api/chat", json={
            "question": "Are there any anomalies?",
            "context": ctx,
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["answer"]
        assert isinstance(data["grounded_on"], list)
        assert isinstance(data["suggested_follow_ups"], list)

    def test_chat_endpoint_returns_grounded_on(self, client):
        resp = client.post("/api/chat", json={"question": "brand mention rate"})
        data = resp.json()
        assert "brand_mention_rate" in data["grounded_on"]

    def test_chat_endpoint_returns_follow_ups(self, client):
        resp = client.post("/api/chat", json={"question": "GEO summary"})
        data = resp.json()
        assert len(data["suggested_follow_ups"]) >= 2

    def test_chat_endpoint_question_too_short_returns_422(self, client):
        resp = client.post("/api/chat", json={"question": ""})
        assert resp.status_code == 422

    def test_chat_endpoint_question_too_long_returns_422(self, client):
        resp = client.post("/api/chat", json={"question": "x" * 501})
        assert resp.status_code == 422
