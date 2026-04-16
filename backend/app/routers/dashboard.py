"""GET /api/dashboard-context — dashboard filter state + Tableau view URL."""

import os
from fastapi import APIRouter, Query
from app.models.schemas import DashboardContextResponse

router = APIRouter()


@router.get("/dashboard-context", response_model=DashboardContextResponse)
def get_dashboard_context(
    platform: str = Query("all"),
    period:   str = Query("last_90d"),
):
    """
    Returns the current dashboard context for the AI layer.
    tableau_view_url is read from TABLEAU_VIEW_URL env var.
    """
    return DashboardContextResponse(
        active_filters=[],
        selected_platform=platform if platform != "all" else None,
        selected_period=period,
        tableau_view_url=os.getenv("TABLEAU_VIEW_URL"),
        summary_metrics={},
    )
