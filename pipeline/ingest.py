"""
Ingestion layer: CSV / JSON → geo_observations table.

Supported formats:
  ingest_csv(path)   — reads a CSV with the standard GEO observation columns
  ingest_json(path)  — reads a JSON array with the same fields

Called by run_pipeline.py; can also be called standalone for incremental loads.
"""

import csv
import json
import sys
from datetime import datetime
from pathlib import Path

# Make project root importable regardless of working directory
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app.db import SessionLocal, engine
from backend.app.models.orm import Base, GeoObservation


def _to_bool(val: str | bool | None) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        return val.strip().lower() in ("true", "1", "yes")
    return False


def _to_bool_nullable(val: str | bool | None):
    """Returns True, False, or None for nullable accuracy_flag."""
    if val is None or val == "":
        return None
    if isinstance(val, bool):
        return val
    return val.strip().lower() in ("true", "1")


def ingest_csv(path: Path) -> int:
    """Read CSV → insert rows into geo_observations. Returns inserted count."""
    db = SessionLocal()
    inserted = 0
    try:
        with open(path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                obs = GeoObservation(
                    ingested_at=datetime.utcnow(),
                    source_file=path.name,
                    query_text=row["query_text"],
                    platform=row["platform"],
                    engine_version=row["engine_version"],
                    observation_date=row["observation_date"],
                    brand_mentioned=_to_bool(row.get("brand_mentioned")),
                    competitor_mentioned=_to_bool(row.get("competitor_mentioned")),
                    mention_order=int(row["mention_order"]) if row.get("mention_order") else None,
                    top_mention=_to_bool(row.get("top_mention")),
                    citation_domain=row.get("citation_domain") or None,
                    answer_summary=row.get("answer_summary", ""),
                    topic_category=row.get("topic_category", ""),
                    content_type=row.get("content_type", ""),
                    sentiment_tone=row.get("sentiment_tone", "neutral"),
                    accuracy_flag=_to_bool_nullable(row.get("accuracy_flag")),
                    raw_json=json.dumps(row),
                )
                db.add(obs)
                inserted += 1
        db.commit()
    finally:
        db.close()
    return inserted


def ingest_json(path: Path) -> int:
    """Read JSON array → insert rows into geo_observations. Returns inserted count."""
    db = SessionLocal()
    inserted = 0
    try:
        with open(path, encoding="utf-8") as f:
            records: list[dict] = json.load(f)
        for row in records:
            obs = GeoObservation(
                ingested_at=datetime.utcnow(),
                source_file=path.name,
                query_text=row.get("query_text", ""),
                platform=row.get("platform", ""),
                engine_version=row.get("engine_version", ""),
                observation_date=row.get("observation_date", ""),
                brand_mentioned=bool(row.get("brand_mentioned", False)),
                competitor_mentioned=bool(row.get("competitor_mentioned", False)),
                mention_order=row.get("mention_order"),
                top_mention=bool(row.get("top_mention", False)),
                citation_domain=row.get("citation_domain"),
                answer_summary=row.get("answer_summary", ""),
                topic_category=row.get("topic_category", ""),
                content_type=row.get("content_type", ""),
                sentiment_tone=row.get("sentiment_tone", "neutral"),
                accuracy_flag=row.get("accuracy_flag"),
                raw_json=json.dumps(row),
            )
            db.add(obs)
            inserted += 1
        db.commit()
    finally:
        db.close()
    return inserted
