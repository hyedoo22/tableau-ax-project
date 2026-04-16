"""GET /api/kpis — KPI cards for the top bar."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.schemas import KpisResponse
from app.services.kpi_service import get_kpi_cards

router = APIRouter()

# Enforce valid platform names so callers get a clear error, not silent empty data
VALID_PLATFORMS = {"all", "ChatGPT", "Perplexity", "Gemini", "Claude"}


def _validate_platform(platform: str) -> str:
    if platform not in VALID_PLATFORMS:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Invalid platform '{platform}'. "
                f"Must be one of: {sorted(VALID_PLATFORMS)}"
            ),
        )
    return platform


@router.get("/kpis", response_model=KpisResponse)
def get_kpis(
    platform: str = Query(
        "all",
        description="Platform to filter by. One of: all, ChatGPT, Perplexity, Gemini, Claude",
    ),
    db: Session = Depends(get_db),
):
    """
    Return the 5 KPI cards for the top bar.

    Reads from geo_kpi_summary (pre-aggregated by the pipeline).
    Returns anomalies=[\"no_data\"] if the pipeline has not been run yet.
    """
    _validate_platform(platform)
    return get_kpi_cards(db, platform=platform)
