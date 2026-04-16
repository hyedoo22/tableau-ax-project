"""
GEO Copilot — Data Pipeline entry point.

Run from project root:
    python -m pipeline.run_pipeline

Steps:
  1. Create DB tables (idempotent)
  2. Generate seed CSV if missing
  3. Ingest CSV → geo_observations
  4. Normalize observations
  5. Aggregate → geo_kpi_summary
"""

import subprocess
import sys
from pathlib import Path

ROOT    = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(BACKEND))

SEED_CSV    = ROOT / "data" / "seed" / "geo_observations.csv"
SEED_SCRIPT = ROOT / "data" / "seed" / "generate_seed.py"


def step1_create_tables():
    print("[1/5] Creating database tables...")
    from app.db import engine
    from app.models.orm import Base
    Base.metadata.create_all(bind=engine)
    print("      Done.")


def step2_seed():
    print("[2/5] Checking seed data...")
    if SEED_CSV.exists():
        print(f"      Found: {SEED_CSV.name}")
        return
    print("      Generating seed data...")
    result = subprocess.run(
        [sys.executable, str(SEED_SCRIPT), "--rows", "80"],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        print(f"      ERROR:\n{result.stderr}")
        sys.exit(1)
    print(result.stdout.strip())


def step3_ingest():
    print("[3/5] Ingesting CSV...")
    from pipeline.ingest import ingest_csv
    n = ingest_csv(SEED_CSV)
    print(f"      Inserted {n} rows.")


def step4_normalize():
    print("[4/5] Normalizing...")
    from pipeline.normalize import normalize_all
    s = normalize_all()
    print(f"      Checked {s['checked']}, fixed {s['fixed']} rows.")


def step5_aggregate():
    print("[5/5] Aggregating KPIs...")
    from pipeline.aggregate import aggregate_all
    n = aggregate_all()
    print(f"      Written {n} summary rows (all + per platform).")


if __name__ == "__main__":
    print("=" * 52)
    print("  Marketing Insight Copilot - GEO Pipeline")
    print("=" * 52)
    step1_create_tables()
    step2_seed()
    step3_ingest()
    step4_normalize()
    step5_aggregate()
    print("=" * 52)
    print("  Pipeline complete. DB ready at data/geo_copilot.db")
    print("=" * 52)
