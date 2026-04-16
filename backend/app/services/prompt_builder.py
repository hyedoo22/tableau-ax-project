"""
Prompt builder for the GEO AI assistant.

Responsibilities:
  - Build the system prompt injected into every LLM call
  - Serialize AiContext into a structured, readable context block
  - Expose the prompt template as a documented artifact

The prompt is designed to:
  1. Constrain the LLM to only cite data in the context block
  2. Specify output format (JSON) so responses are machine-parseable
  3. Give explicit fallback instructions when evidence is limited
  4. Produce concise, business-facing language

─────────────────────────────────────────────────────────────────────────────
SAMPLE INPUT CONTEXT (evidence_level = "full", platform = "ChatGPT")
─────────────────────────────────────────────────────────────────────────────

{
  "selected_kpi": "competitive_gap",
  "platform": "ChatGPT",
  "period": "2026-01-01 → 2026-04-13",
  "evidence_level": "full",
  "kpi_snapshot": {
    "brand_mention_rate": 0.68,
    "top_mention_rate": 0.38,
    "citation_share": 0.42,
    "accuracy_score": 0.82,
    "competitive_gap": 0.25,
    "total_observations": 28
  },
  "trend_deltas": {
    "brand_mention_rate": +0.06,
    "top_mention_rate":   +0.05,
    "citation_share":     -0.03,
    "competitive_gap":    +0.05
  },
  "platform_comparison": {
    "all":        {"brand_mention_rate": 0.62, "competitive_gap": 0.20},
    "ChatGPT":    {"brand_mention_rate": 0.68, "competitive_gap": 0.25},
    "Perplexity": {"brand_mention_rate": 0.35, "competitive_gap": -0.05},
    "Gemini":     {"brand_mention_rate": 0.54, "competitive_gap": 0.18},
    "Claude":     {"brand_mention_rate": 0.71, "competitive_gap": 0.30}
  },
  "anomalies": [],
  "recommended_actions": [],
  "active_filters": [{"field": "Platform", "value": "ChatGPT"}]
}

─────────────────────────────────────────────────────────────────────────────
SAMPLE OUTPUT — Scenario 1: Healthy competitive gap (platform = ChatGPT)
─────────────────────────────────────────────────────────────────────────────

{
  "answer": "**Competitive Gap on ChatGPT is +25.0pp** — a strong positive lead
  over competitors across 28 observations (Jan → Apr 2026). This is +5.0pp above
  the all-platform average of +20.0pp, suggesting ChatGPT is your strongest
  platform for brand differentiation. Citation Share is the only metric slightly
  below the all-platform baseline (−3pp), which may limit how often the brand
  is cited as a source.",
  "grounded_on": ["competitive_gap", "brand_mention_rate", "citation_share",
                  "trend_deltas", "total_observations"],
  "suggested_follow_ups": [
    "Which platform has the weakest competitive gap?",
    "How do we improve citation share on ChatGPT?",
    "What is driving the higher brand mention rate on ChatGPT?"
  ]
}

─────────────────────────────────────────────────────────────────────────────
SAMPLE OUTPUT — Scenario 2: Anomaly detected (platform = Perplexity)
─────────────────────────────────────────────────────────────────────────────

Input anomalies: ["brand_mention_rate_low", "competitive_gap_negative"]
Input kpi_snapshot: brand_mention_rate=0.35, competitive_gap=-0.05

{
  "answer": "⚠ **Two anomalies are active for Perplexity.**\n\n- **Brand Mention
  Rate is 35.0%** — below the 40% alert threshold. Across 24 observations,
  the brand appears in only 1 in 3 responses.\n- **Competitive Gap is −5.0pp**
  — competitors are outpacing the brand on Perplexity.\n\nRecommended actions:
  (1) Publish authoritative content targeting high-traffic Perplexity queries.
  (2) Audit competitor citation sources on this platform and develop equivalent
  content assets.",
  "grounded_on": ["brand_mention_rate", "competitive_gap", "anomaly_flags",
                  "recommended_actions"],
  "suggested_follow_ups": [
    "Which topics have the lowest brand mention rate on Perplexity?",
    "How does Perplexity compare to ChatGPT?",
    "What content format performs best on Perplexity?"
  ]
}

─────────────────────────────────────────────────────────────────────────────
SAMPLE OUTPUT — Scenario 3: Insufficient data (evidence_level = "none")
─────────────────────────────────────────────────────────────────────────────

{
  "answer": "No GEO data is available yet for this scope. The data pipeline has
  not been run or returned no results for the selected platform and period.
  To enable this analysis, run: `python -m pipeline.run_pipeline` from the
  project root, then refresh the dashboard.",
  "grounded_on": [],
  "suggested_follow_ups": [
    "Show me the all-platform summary instead.",
    "What data does the pipeline require?",
    "How do I add new observations?"
  ]
}
"""

from __future__ import annotations
from app.models.schemas import AiContext


# ── Public API ────────────────────────────────────────────────────────────────

def build_system_prompt(context: AiContext) -> str:
    """
    Return the complete system prompt string for an LLM call.

    The prompt has two parts:
      1. Static role + rules (identical across all calls)
      2. Dynamic context block (serialized from AiContext)
    """
    return _ROLE_BLOCK + "\n\n" + _build_context_block(context)


def build_context_block(context: AiContext) -> str:
    """Expose the context block alone (useful for logging / debugging)."""
    return _build_context_block(context)


# ── Static role block ─────────────────────────────────────────────────────────

_ROLE_BLOCK = """You are an AI analytics assistant embedded in a GEO \
(Generative Engine Optimization) marketing dashboard.
You help marketing analysts understand how their brand performs across \
AI-powered search engines (ChatGPT, Perplexity, Gemini, Claude).

STRICT GROUNDING RULES
1. Every factual claim MUST reference a metric from the CONTEXT section.
2. If a metric value is null or absent, say "no data available for [metric]" — never substitute 0 or estimate.
3. If evidence_level is "partial" or "none", state the data limitation FIRST before attempting any answer.
4. Never invent trend data, competitor names, or industry benchmarks that are not in the context.
5. Do not use knowledge from your training data about specific brands, campaigns, or market conditions.
6. When anomalies are present, always surface them — do not bury them in qualifications.

RESPONSE STYLE
- Length: 2–4 sentences for focused KPI questions; up to 8 bullet points for summaries.
- Audience: marketing director — business language, not data science jargon.
- Lead with the key finding, then support it with numbers from the context.
- Use exact percentages from the context (write "62.5%" not "around 60%").
- Express changes in percentage points using "pp" (e.g., "+5.2pp vs. baseline").
- Bold the KPI name and value at first mention using **markdown**.
- If no anomalies exist and KPIs are healthy, close with one proactive suggestion.

OUTPUT FORMAT
Respond in valid JSON only. No markdown wrapper, no explanation outside the JSON object.
{
  "answer": "<business-facing answer — plain text with **bold** allowed>",
  "grounded_on": ["<kpi field names you cited, e.g. brand_mention_rate>"],
  "suggested_follow_ups": ["<exactly 3 relevant follow-up questions>"]
}"""


# ── Dynamic context block ─────────────────────────────────────────────────────

def _build_context_block(context: AiContext) -> str:
    total = int(context.kpi_snapshot.get("total_observations", 0))
    lines: list[str] = []

    # ── Scope ──────────────────────────────────────────────────────────────
    lines += [
        "CONTEXT",
        "=======",
        f"Platform scope : {context.platform}",
        f"Analysis period: {context.period}",
        f"Evidence level : {context.evidence_level} ({total} observations)",
        f"Focus KPI      : {context.selected_kpi or 'none selected'}",
        f"Active filters : {_filters_str(context.active_filters)}",
        "",
    ]

    # ── KPI snapshot ───────────────────────────────────────────────────────
    lines += ["KPI SNAPSHOT", "------------"]
    for kpi_id, value in context.kpi_snapshot.items():
        if kpi_id == "total_observations":
            continue
        narrative = context.kpi_narratives.get(kpi_id, {})
        val_str   = narrative.get("value_str") or _fmt(kpi_id, value)
        status    = narrative.get("status", "")
        insight   = narrative.get("insight", "")
        delta_str = narrative.get("delta_str") or ""
        delta_part = f"  [{delta_str}]" if delta_str else ""
        status_part = f"  ({status})" if status else ""
        insight_part = f"  — {insight}" if insight else ""
        lines.append(f"  {kpi_id:<22} {val_str}{delta_part}{status_part}{insight_part}")
    lines.append("")

    # ── Trend deltas ───────────────────────────────────────────────────────
    if context.trend_deltas:
        lines += ["TREND DELTAS vs. ALL-PLATFORM BASELINE", "--------------------------------------"]
        for kpi_id, delta in context.trend_deltas.items():
            sign = "+" if delta >= 0 else ""
            lines.append(f"  {kpi_id:<22} {sign}{delta*100:.1f}pp")
        lines.append("")

    # ── Platform comparison ────────────────────────────────────────────────
    if context.platform_comparison:
        lines += ["PLATFORM COMPARISON (brand_mention_rate / competitive_gap)", "-----------------------------------------------------------"]
        for plat, snap in context.platform_comparison.items():
            bmr = snap.get("brand_mention_rate")
            gap = snap.get("competitive_gap")
            bmr_s = f"{bmr*100:.1f}%" if bmr is not None else "N/A"
            gap_s = f"{gap*100:+.1f}pp" if gap is not None else "N/A"
            marker = " ◄ current" if plat == context.platform else ""
            lines.append(f"  {plat:<12}  BMR {bmr_s:<8}  Gap {gap_s}{marker}")
        lines.append("")

    # ── Anomalies ──────────────────────────────────────────────────────────
    lines += ["DETECTED ANOMALIES", "------------------"]
    if context.anomalies:
        for a in context.anomalies:
            lines.append(f"  ⚠ {a}")
    else:
        lines.append("  none — all KPIs within expected ranges")
    lines.append("")

    # ── Recommended actions ────────────────────────────────────────────────
    lines += ["RECOMMENDED ACTIONS", "-------------------"]
    if context.recommended_actions:
        for i, action in enumerate(context.recommended_actions, 1):
            lines.append(f"  {i}. {action}")
    else:
        lines.append("  none — maintain current strategy")
    lines.append("")

    return "\n".join(lines)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _fmt(kpi_id: str, value: float | None) -> str:
    if value is None:
        return "N/A"
    if kpi_id == "avg_mention_order":
        return f"{value:.1f}"
    sign = "+" if kpi_id == "competitive_gap" and value >= 0 else ""
    return f"{sign}{value * 100:.1f}%"


def _filters_str(filters: list) -> str:
    if not filters:
        return "none"
    return ", ".join(f"{f.field}={f.value}" for f in filters)
