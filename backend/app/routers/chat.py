"""
Chat router: handles POST /api/chat
Currently uses mock intent detection.
Future: replace detect_mock_intent() with an LLM API call (OpenAI / Anthropic).
"""

from fastapi import APIRouter
from app.models.chat import ChatRequest, ChatResponse, FilterInstruction
from typing import Optional, Tuple

router = APIRouter()


def detect_mock_intent(
    question: str,
) -> Tuple[str, Optional[FilterInstruction], str]:
    """
    Mock intent detection based on keyword matching.

    Returns:
        (intent, filter_instruction, answer)

    TODO: Replace with LLM call:
        response = openai.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "user", "content": question}],
            ...
        )
    """
    q = question.lower()

    # --- Region filter ---
    if any(kw in q for kw in ["region", "지역", "지방"]):
        if any(kw in q for kw in ["west", "서부", "서"]):
            return (
                "filter_by_region",
                FilterInstruction(field="Region", value="West", action="filter"),
                "서부 지역(West)으로 필터링했습니다. 대시보드에 서부 데이터만 표시됩니다.",
            )
        if any(kw in q for kw in ["east", "동부", "동"]):
            return (
                "filter_by_region",
                FilterInstruction(field="Region", value="East", action="filter"),
                "동부 지역(East)으로 필터링했습니다.",
            )
        if any(kw in q for kw in ["central", "중부", "중앙"]):
            return (
                "filter_by_region",
                FilterInstruction(field="Region", value="Central", action="filter"),
                "중부 지역(Central)으로 필터링했습니다.",
            )
        if any(kw in q for kw in ["south", "남부", "남"]):
            return (
                "filter_by_region",
                FilterInstruction(field="Region", value="South", action="filter"),
                "남부 지역(South)으로 필터링했습니다.",
            )
        return (
            "filter_by_region",
            None,
            "어느 지역을 보고 싶으신가요? (West, East, Central, South)",
        )

    # --- Trend / time series view ---
    if any(kw in q for kw in ["trend", "추세", "시간", "월별", "분기", "연도", "시계열"]):
        return (
            "show_trend",
            FilterInstruction(field="View", value="TimeSeries", action="change_view"),
            "시계열 추세 뷰로 전환합니다. 매출 트렌드를 확인할 수 있습니다.",
        )

    # --- Category filter ---
    if any(kw in q for kw in ["category", "카테고리", "분류"]):
        if any(kw in q for kw in ["tech", "기술"]):
            return (
                "filter_by_category",
                FilterInstruction(field="Category", value="Technology", action="filter"),
                "기술(Technology) 카테고리로 필터링했습니다.",
            )
        if any(kw in q for kw in ["furniture", "가구"]):
            return (
                "filter_by_category",
                FilterInstruction(field="Category", value="Furniture", action="filter"),
                "가구(Furniture) 카테고리로 필터링했습니다.",
            )
        return (
            "filter_by_category",
            None,
            "어느 카테고리를 보고 싶으신가요? (Technology, Furniture, Office Supplies)",
        )

    # --- Sales / revenue summary ---
    if any(kw in q for kw in ["sales", "매출", "revenue", "수익", "합계", "total"]):
        return (
            "show_summary",
            None,
            "현재 전체 매출 합계는 $2,297,201입니다. (mock 데이터) 특정 지역이나 기간을 지정하면 더 자세히 볼 수 있습니다.",
        )

    # --- Reset / show all ---
    if any(kw in q for kw in ["reset", "초기화", "전체", "all", "모두"]):
        return (
            "reset_filters",
            FilterInstruction(field="All", value="*", action="filter"),
            "모든 필터를 초기화하고 전체 데이터를 표시합니다.",
        )

    # --- Default fallback ---
    return (
        "general_query",
        None,
        f"'{question}'에 대한 분석입니다. 현재 대시보드는 전체 데이터를 보여주고 있습니다. "
        "지역(예: '서부 지역'), 카테고리(예: '기술 카테고리'), 또는 추세(예: '시간별 추세')를 물어보세요.",
    )


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    """
    Process a natural language question and return:
    - intent: what the user wants to do
    - filter_instruction: dashboard action to execute (if any)
    - answer: natural language response

    Future: integrate LLM here for real intent detection and answer generation.
    """
    intent, filter_instruction, answer = detect_mock_intent(request.question)

    return ChatResponse(
        intent=intent,
        filter_instruction=filter_instruction,
        answer=answer,
        session_id=request.session_id or "mock-session-001",
    )
