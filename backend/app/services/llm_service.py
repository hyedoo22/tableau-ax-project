"""
LLM service: generates AI answers grounded in AiContext.

LLM_MODE (set in .env):
  "mock"      — template-based responses, zero API cost (default)
  "openai"    — OpenAI GPT-4o  (requires OPENAI_API_KEY)
  "anthropic" — Anthropic Claude (requires ANTHROPIC_API_KEY)

Mock mode uses the full AiContext — trend_deltas, platform_comparison,
kpi_narratives, evidence_level — so answers are data-accurate without
any LLM cost, suitable for demoing the PoC.

Real LLM modes pass the structured context as the system prompt via
prompt_builder.build_system_prompt() and parse the JSON response.
"""

from __future__ import annotations
import json
import os
import re

from app.models.schemas import AiContext
from app.services.prompt_builder import build_system_prompt

LLM_MODE = os.getenv("LLM_MODE", "mock")


# ── Public entry point ────────────────────────────────────────────────────────

def generate_answer(question: str, context: AiContext) -> dict:
    """
    Returns:
      { answer: str, grounded_on: list[str], suggested_follow_ups: list[str] }
    """
    if LLM_MODE == "openai":
        return _openai_answer(question, context)
    if LLM_MODE == "anthropic":
        return _anthropic_answer(question, context)
    return _mock_answer(question, context)


# ── OpenAI (GPT-4o) ───────────────────────────────────────────────────────────

def _openai_answer(question: str, context: AiContext) -> dict:
    """
    Live implementation. Activate with LLM_MODE=openai + OPENAI_API_KEY.

    Install: pip install openai
    """
    try:
        import openai  # type: ignore
    except ImportError:
        raise RuntimeError("openai package not installed. Run: pip install openai")

    client = openai.OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    response = client.chat.completions.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4o"),
        response_format={"type": "json_object"},
        temperature=0.2,
        messages=[
            {"role": "system", "content": build_system_prompt(context)},
            {"role": "user",   "content": question},
        ],
    )

    raw = response.choices[0].message.content or "{}"
    return _parse_llm_json(raw)


# ── Anthropic (Claude) ────────────────────────────────────────────────────────

def _anthropic_answer(question: str, context: AiContext) -> dict:
    """
    Live implementation. Activate with LLM_MODE=anthropic + ANTHROPIC_API_KEY.

    Install: pip install anthropic
    """
    try:
        import anthropic  # type: ignore
    except ImportError:
        raise RuntimeError("anthropic package not installed. Run: pip install anthropic")

    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

    system_prompt = build_system_prompt(context)

    # Append JSON instruction to system prompt (Anthropic doesn't have a
    # native json_object response_format like OpenAI, so we reinforce it here)
    system_prompt += (
        "\n\nIMPORTANT: Your entire response must be a single valid JSON object. "
        "Do not wrap it in markdown code fences."
    )

    message = client.messages.create(
        model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6"),
        max_tokens=1024,
        temperature=0.2,
        system=system_prompt,
        messages=[{"role": "user", "content": question}],
    )

    raw = message.content[0].text if message.content else "{}"
    return _parse_llm_json(raw)


# ── Mock mode ─────────────────────────────────────────────────────────────────

def _mock_answer(question: str, context: AiContext) -> dict:
    """
    Template-based routing. Uses all AiContext fields including
    trend_deltas, platform_comparison, kpi_narratives, and evidence_level
    so mock answers are data-accurate for demos.
    """

    # ── Guard: no data ─────────────────────────────────────────────────────
    if context.evidence_level == "none" or not context.kpi_snapshot:
        return _r(
            "No GEO data is available yet for this scope. "
            "Run the pipeline first: `python -m pipeline.run_pipeline`, "
            "then refresh the dashboard.",
            [],
            [
                "Show me the all-platform summary instead.",
                "What data does the pipeline require?",
                "How do I add new observations?",
            ],
        )

    # ── Guard: partial data warning ────────────────────────────────────────
    partial_prefix = ""
    if context.evidence_level == "partial":
        n = int(context.kpi_snapshot.get("total_observations", 0))
        partial_prefix = (
            f"⚠ Limited data: only {n} observations available — "
            "interpret these figures with caution.\n\n"
        )

    # ── Extract values ─────────────────────────────────────────────────────
    kpi  = context.kpi_snapshot
    narr = context.kpi_narratives        # {kpi_id: dict}
    deltas = context.trend_deltas        # {kpi_id: float}
    comp   = context.platform_comparison # {platform: {kpi_id: float}}

    total  = int(kpi.get("total_observations", 0))
    bmr    = kpi.get("brand_mention_rate") or 0.0
    tmr    = kpi.get("top_mention_rate")   or 0.0
    cs     = kpi.get("citation_share")     or 0.0
    acc    = kpi.get("accuracy_score")              # may be None
    gap    = kpi.get("competitive_gap")    or 0.0
    amo    = kpi.get("avg_mention_order")
    plat   = context.platform
    period = context.period

    # Helper: get narrative insight for a KPI
    def insight(kpi_id: str) -> str:
        n = narr.get(kpi_id, {})
        return n.get("insight", "")

    # Helper: delta phrase
    def delta_phrase(kpi_id: str) -> str:
        d = deltas.get(kpi_id)
        if d is None:
            return ""
        sign = "+" if d >= 0 else ""
        return f" ({sign}{d*100:.1f}pp vs. all-platform baseline)"

    q = question.lower()

    # ── Route by topic ─────────────────────────────────────────────────────

    if _has(q, "brand mention", "brand_mention"):
        threshold_note = " ⚠ Below the 40% alert threshold." if bmr < 0.40 else ""
        return _r(
            partial_prefix +
            f"**Brand Mention Rate is {bmr*100:.1f}%**{delta_phrase('brand_mention_rate')} "
            f"across {total} observations ({plat}, {period}).{threshold_note} "
            f"{insight('brand_mention_rate')}",
            ["brand_mention_rate", "total_observations"],
            [
                "Which platform has the highest brand mention rate?",
                "How does our top mention rate compare?",
                "What actions can improve brand mentions?",
            ],
        )

    if _has(q, "top mention", "top_mention", "first position", "first mention"):
        note = "Strong first-position presence." if tmr > 0.25 else \
               "⚠ Below the 15% threshold — push for earlier positioning."
        return _r(
            partial_prefix +
            f"**Top Mention Rate is {tmr*100:.1f}%**{delta_phrase('top_mention_rate')} "
            f"({plat}, {period}). {note} "
            f"{insight('top_mention_rate')}",
            ["top_mention_rate"],
            [
                "What content format earns first-position mentions?",
                "Which platform has the best top mention rate?",
                "How does top mention rate relate to citation share?",
            ],
        )

    if _has(q, "accuracy", "accurate", "accuracy_score", "aligned", "alignment"):
        if acc is None:
            return _r(
                partial_prefix +
                "**Accuracy Score is N/A** — no observations have been assessed yet. "
                "Add `accuracy_flag` values to your seed data or ingestion pipeline "
                "to enable this metric.",
                ["accuracy_score"],
                [
                    "What is the brand mention rate?",
                    "What is the citation share?",
                    "Are there any anomalies?",
                ],
            )
        note = "Brand messaging is well-aligned in AI responses." if acc >= 0.80 else \
               "Partially aligned — some inaccuracies detected." if acc >= 0.60 else \
               "⚠ Below 60% threshold — AI responses may be misrepresenting the brand."
        return _r(
            partial_prefix +
            f"**Accuracy Score is {acc*100:.1f}%**{delta_phrase('accuracy_score')} "
            f"({plat}, {period}). Of assessed brand mentions, {acc*100:.1f}% were accurate. "
            f"{note}",
            ["accuracy_score"],
            [
                "What is causing accuracy issues?",
                "Which platform shows the best accuracy?",
                "What actions should I take for accuracy?",
            ],
        )

    if _has(q, "citation"):
        cited_n = int(cs * total)
        note = "Good citation coverage." if cs > 0.45 else \
               "Moderate citation coverage — expand content assets." if cs > 0.25 else \
               "⚠ Low citation share — brand content is underrepresented."
        return _r(
            partial_prefix +
            f"**Citation Share is {cs*100:.1f}%**{delta_phrase('citation_share')}. "
            f"Brand content is cited in approximately {cited_n} of {total} AI responses "
            f"({plat}, {period}). {note}",
            ["citation_share", "total_observations"],
            [
                "Which domains are citing us most?",
                "How do we increase citation share?",
                "How does citation share compare across platforms?",
            ],
        )

    if _has(q, "competitive", "competitor", "gap"):
        direction = "favorable" if gap > 0 else "unfavorable ⚠"
        gap_note  = f"The brand leads competitors by {abs(gap)*100:.1f}pp." if gap > 0 else \
                    f"Competitors outpace the brand by {abs(gap)*100:.1f}pp."
        return _r(
            partial_prefix +
            f"**Competitive Gap is {gap*100:+.1f}pp** ({direction})"
            f"{delta_phrase('competitive_gap')} ({plat}, {period}). "
            f"{gap_note} {insight('competitive_gap')}",
            ["competitive_gap", "brand_mention_rate"],
            [
                "Which platform has the weakest competitive gap?",
                "What content can close the competitive gap?",
                "Which competitors are gaining ground?",
            ],
        )

    if _has(q, "platform", "compare", "comparison", "which platform", "best platform"):
        if not comp:
            return _r(
                "No platform comparison data is available.",
                [],
                ["Show me the overall GEO summary."],
            )
        lines = ["**Platform comparison — Brand Mention Rate / Competitive Gap:**\n"]
        for p, snap in sorted(comp.items()):
            if p == "all":
                continue
            b = snap.get("brand_mention_rate")
            g = snap.get("competitive_gap")
            b_str = f"{b*100:.1f}%" if b is not None else "N/A"
            g_str = f"{g*100:+.1f}pp" if g is not None else "N/A"
            lines.append(f"- **{p}**: BMR {b_str}, Gap {g_str}")
        best_bmr = max(
            ((p, s) for p, s in comp.items() if p != "all" and s.get("brand_mention_rate")),
            key=lambda x: x[1]["brand_mention_rate"],
            default=(None, {}),
        )
        if best_bmr[0]:
            lines.append(f"\n**{best_bmr[0]}** has the highest brand mention rate "
                         f"({best_bmr[1]['brand_mention_rate']*100:.1f}%).")
        return _r(
            "\n".join(lines),
            ["brand_mention_rate", "competitive_gap"],
            [
                "Why does ChatGPT have a different brand mention rate?",
                "Which platform should we prioritize?",
                "How do we improve performance on Perplexity?",
            ],
        )

    if _has(q, "anomal", "alert", "issue", "problem", "flag"):
        if context.anomalies:
            anomaly_lines = "\n".join(f"- ⚠ `{a}`" for a in context.anomalies)
            action_lines  = "\n".join(f"  {i+1}. {a}"
                                      for i, a in enumerate(context.recommended_actions))
            return _r(
                partial_prefix +
                f"**{len(context.anomalies)} active anomal{'y' if len(context.anomalies)==1 else 'ies'} "
                f"detected** ({plat}, {period}):\n\n"
                f"{anomaly_lines}\n\n"
                f"**Recommended actions:**\n{action_lines}",
                ["anomaly_flags", "recommended_actions"],
                [
                    "What is the brand mention rate?",
                    "How does the competitive gap look?",
                    "How do we improve top mention rate?",
                ],
            )
        return _r(
            f"No anomalies detected for {plat} ({period}). "
            "All KPIs are within expected ranges. "
            "Focus on maintaining citation share and monitoring for platform-level shifts.",
            ["anomaly_flags"],
            [
                "Show me the full KPI summary.",
                "How does our platform comparison look?",
                "What is the competitive gap trend?",
            ],
        )

    if _has(q, "action", "recommend", "improve", "next step", "what should"):
        if context.recommended_actions:
            lines = "\n".join(f"- {a}" for a in context.recommended_actions)
            return _r(
                partial_prefix +
                f"**Recommended actions for {plat} ({period}):**\n\n{lines}",
                ["anomaly_flags", "brand_mention_rate", "competitive_gap"],
                [
                    "What is the brand mention rate?",
                    "Show the competitive gap detail.",
                    "Which platform should I prioritize?",
                ],
            )
        return _r(
            f"All KPIs look healthy for {plat} ({period}). "
            "No urgent actions are needed. "
            "Focus on maintaining citation share and monitoring for any platform-level shifts.",
            ["brand_mention_rate"],
            [
                "Show me the platform comparison.",
                "What is the top mention rate?",
                "Are there any anomalies?",
            ],
        )

    if _has(q, "summary", "overview", "dashboard", "all kpi", "kpi summary"):
        acc_str = f"{acc*100:.1f}%" if acc is not None else "N/A"
        anomaly_line = (
            f"\n- Anomalies: {', '.join(context.anomalies)}"
            if context.anomalies else ""
        )
        return _r(
            partial_prefix +
            f"**GEO Summary — {plat} ({period})**\n\n"
            f"- Brand Mention Rate : {bmr*100:.1f}%{delta_phrase('brand_mention_rate')}\n"
            f"- Top Mention Rate   : {tmr*100:.1f}%{delta_phrase('top_mention_rate')}\n"
            f"- Citation Share     : {cs*100:.1f}%{delta_phrase('citation_share')}\n"
            f"- Accuracy Score     : {acc_str}\n"
            f"- Competitive Gap    : {gap*100:+.1f}pp{delta_phrase('competitive_gap')}\n"
            f"- Observations       : {total}"
            f"{anomaly_line}",
            [
                "brand_mention_rate", "top_mention_rate", "citation_share",
                "accuracy_score", "competitive_gap", "total_observations",
            ],
            [
                "Are there any anomalies or alerts?",
                "What actions are recommended?",
                "How do the platforms compare?",
            ],
        )

    # ── Fallback: general response using all 5 KPIs ────────────────────────
    acc_str = f"{acc*100:.1f}%" if acc is not None else "N/A"
    anomaly_note = (
        f" ⚠ {len(context.anomalies)} active anomal{'y' if len(context.anomalies)==1 else 'ies'}."
        if context.anomalies else " All KPIs within range."
    )
    return _r(
        partial_prefix +
        f"Based on {total} GEO observations ({plat}, {period}): "
        f"Brand Mention Rate {bmr*100:.1f}%, Top Mention {tmr*100:.1f}%, "
        f"Citation Share {cs*100:.1f}%, Accuracy {acc_str}, "
        f"Competitive Gap {gap*100:+.1f}pp.{anomaly_note} "
        "Ask about a specific KPI, platform comparison, or anomalies for more detail.",
        ["brand_mention_rate", "top_mention_rate", "citation_share",
         "accuracy_score", "competitive_gap"],
        [
            "Are there any anomalies?",
            "How do the platforms compare?",
            "What actions are recommended?",
        ],
    )


# ── JSON helpers ──────────────────────────────────────────────────────────────

def _parse_llm_json(raw: str) -> dict:
    """
    Parse JSON from an LLM response.
    Strips markdown code fences if the model wraps the JSON anyway.
    Falls back to a safe error dict rather than raising.
    """
    # Strip ```json ... ``` wrappers
    cleaned = re.sub(r"^```(?:json)?\s*", "", raw.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned.strip())

    try:
        parsed = json.loads(cleaned)
        # Ensure required keys exist
        return {
            "answer":               parsed.get("answer", raw),
            "grounded_on":          parsed.get("grounded_on", []),
            "suggested_follow_ups": parsed.get("suggested_follow_ups", []),
        }
    except json.JSONDecodeError:
        return {
            "answer":               raw,
            "grounded_on":          [],
            "suggested_follow_ups": [],
        }


def _has(text: str, *keywords: str) -> bool:
    return any(kw in text for kw in keywords)


def _r(answer: str, grounded_on: list, follow_ups: list) -> dict:
    return {
        "answer":               answer,
        "grounded_on":          grounded_on,
        "suggested_follow_ups": follow_ups,
    }
