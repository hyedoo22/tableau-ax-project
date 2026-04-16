"""
Normalization layer: validates and cleans geo_observations rows in-place.

Rules applied:
  - Platform name casing fix
  - mention_order clamped to 1–10
  - top_mention consistency with mention_order
  - sentiment_tone mapped to valid set
  - content_type mapped to valid set

Does NOT delete rows. Fixes values in place and commits.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app.db import SessionLocal
from backend.app.models.orm import GeoObservation

VALID_PLATFORMS     = {"ChatGPT", "Perplexity", "Gemini", "Claude"}
VALID_SENTIMENTS    = {"positive", "neutral", "negative"}
VALID_CONTENT_TYPES = {"comparison", "recommendation", "explanation", "review", "tutorial"}


def normalize_all() -> dict:
    """
    Iterate all observations, apply normalization rules.
    Returns a stats dict: { checked, fixed, invalid }.
    """
    db = SessionLocal()
    stats = {"checked": 0, "fixed": 0}
    try:
        for row in db.query(GeoObservation).all():
            stats["checked"] += 1
            changed = False

            # Fix platform casing
            if row.platform not in VALID_PLATFORMS:
                candidate = row.platform.strip().title()
                if candidate in VALID_PLATFORMS:
                    row.platform = candidate
                    changed = True

            # Clamp mention_order
            if row.mention_order is not None and not (1 <= row.mention_order <= 10):
                row.mention_order = None
                changed = True

            # top_mention must align with mention_order == 1
            if row.top_mention and row.mention_order != 1:
                row.top_mention = False
                changed = True
            if not row.top_mention and row.mention_order == 1 and row.brand_mentioned:
                row.top_mention = True
                changed = True

            # Normalize sentiment
            if row.sentiment_tone not in VALID_SENTIMENTS:
                row.sentiment_tone = "neutral"
                changed = True

            # Normalize content_type
            if row.content_type not in VALID_CONTENT_TYPES:
                row.content_type = "explanation"
                changed = True

            if changed:
                stats["fixed"] += 1

        db.commit()
    finally:
        db.close()
    return stats
