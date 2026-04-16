"""
Database connection factory.

Uses SQLite for MVP (zero infrastructure).
Switch DATABASE_URL in .env to postgresql://... for production.

Path resolution: SQLite paths like sqlite:///./data/geo_copilot.db
are converted to absolute paths so the DB file is always created
at the project root, regardless of which directory you run from.
"""

import os
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

load_dotenv()

_raw = os.getenv("DATABASE_URL", "sqlite:///./data/geo_copilot.db")

# Resolve relative SQLite paths to project root
if _raw.startswith("sqlite:///./"):
    _rel  = _raw.replace("sqlite:///./", "")
    # This file lives at backend/app/db.py → parents[2] = project root
    _abs  = Path(__file__).resolve().parents[2] / _rel
    _abs.parent.mkdir(parents=True, exist_ok=True)
    DATABASE_URL = f"sqlite:///{_abs}"
else:
    DATABASE_URL = _raw

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},  # required for SQLite
    echo=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """FastAPI dependency — yields a session, guarantees cleanup."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
