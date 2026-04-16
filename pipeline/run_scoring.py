"""
run_scoring.py — SQLAlchemy-free pipeline runner.

Uses only Python standard library (sqlite3, csv, math, json).
Recreates geo_copilot.db from scratch, ingests the seed CSV,
and computes all KPIs including the 4 new GEO-paper metrics.

Usage:
    python3 pipeline/run_scoring.py
"""

import csv
import json
import math
import os
import sqlite3
from datetime import datetime
from pathlib import Path

# ── Paths ─────────────────────────────────────────────────────────────────
BASE_DIR  = Path(__file__).resolve().parents[1]
DB_PATH   = BASE_DIR / "data" / "geo_copilot.db"
CSV_PATH  = BASE_DIR / "data" / "seed" / "geo_observations.csv"

# ── Schema ────────────────────────────────────────────────────────────────

DDL_OBSERVATIONS = """
CREATE TABLE IF NOT EXISTS geo_observations (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    ingested_at          TEXT,
    source_file          TEXT,
    query_text           TEXT NOT NULL,
    platform             TEXT,
    engine_version       TEXT,
    observation_date     TEXT,
    brand_mentioned      INTEGER DEFAULT 0,
    competitor_mentioned INTEGER DEFAULT 0,
    mention_order        INTEGER,
    top_mention          INTEGER DEFAULT 0,
    citation_domain      TEXT,
    answer_summary       TEXT,
    topic_category       TEXT,
    content_type         TEXT,
    sentiment_tone       TEXT,
    accuracy_flag        INTEGER,
    raw_json             TEXT
);
"""

DDL_KPI_SUMMARY = """
CREATE TABLE IF NOT EXISTS geo_kpi_summary (
    id                           INTEGER PRIMARY KEY AUTOINCREMENT,
    computed_at                  TEXT,
    period_start                 TEXT,
    period_end                   TEXT,
    platform                     TEXT,
    -- original KPIs
    brand_mention_rate           REAL,
    top_mention_rate             REAL,
    citation_share               REAL,
    accuracy_score               REAL,
    competitive_gap              REAL,
    avg_mention_order            REAL,
    -- GEO paper KPIs (Aggarwal et al., KDD 2024)
    position_adjusted_score      REAL,
    share_of_voice               REAL,
    sentiment_score              REAL,
    subjective_impression_score  REAL,
    total_observations           INTEGER,
    anomaly_flags                TEXT
);
"""


def _bool(val: str) -> bool | None:
    """Parse CSV boolean strings."""
    if val is None or val.strip() == "":
        return None
    return val.strip().lower() == "true"


def _int(val: str) -> int | None:
    try:
        return int(val.strip())
    except (ValueError, AttributeError):
        return None


# ── Step 1: create tables ─────────────────────────────────────────────────

def create_tables(conn: sqlite3.Connection) -> None:
    conn.execute("DROP TABLE IF EXISTS geo_kpi_summary")
    conn.execute("DROP TABLE IF EXISTS geo_observations")
    conn.execute(DDL_OBSERVATIONS)
    conn.execute(DDL_KPI_SUMMARY)
    conn.commit()
    print("[1/3] Tables created.")


# ── Step 2: ingest CSV ────────────────────────────────────────────────────

def ingest_csv(conn: sqlite3.Connection) -> int:
    if not CSV_PATH.exists():
        print(f"[2/3] CSV not found at {CSV_PATH} — skipping ingest.")
        return 0

    now = datetime.utcnow().isoformat()
    inserted = 0
    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            accuracy_raw = _bool(row.get("accuracy_flag", ""))
            accuracy_int = None if accuracy_raw is None else (1 if accuracy_raw else 0)

            conn.execute("""
                INSERT INTO geo_observations (
                    ingested_at, source_file, query_text, platform, engine_version,
                    observation_date, brand_mentioned, competitor_mentioned,
                    mention_order, top_mention, citation_domain, answer_summary,
                    topic_category, content_type, sentiment_tone, accuracy_flag
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (
                now,
                str(CSV_PATH.name),
                row["query_text"],
                row["platform"],
                row.get("engine_version", ""),
                row["observation_date"],
                1 if _bool(row.get("brand_mentioned")) else 0,
                1 if _bool(row.get("competitor_mentioned")) else 0,
                _int(row.get("mention_order")),
                1 if _bool(row.get("top_mention")) else 0,
                row.get("citation_domain") or None,
                row.get("answer_summary", ""),
                row.get("topic_category", ""),
                row.get("content_type", ""),
                row.get("sentiment_tone", ""),
                accuracy_int,
            ))
            inserted += 1

    conn.commit()
    print(f"[2/3] Ingested {inserted} rows from {CSV_PATH.name}.")
    return inserted


# ── Step 3: aggregate KPIs ────────────────────────────────────────────────

_CONTENT_TYPES = {"recommendation", "comparison", "review", "listing", "explanation"}
_MAX_TOPIC_CATS = 10


def _compute_kpis(rows: list[dict]) -> dict | None:
    total = len(rows)
    if total == 0:
        return None

    brand_rows     = [r for r in rows if r["brand_mentioned"]]
    brand_n        = len(brand_rows)
    competitor_n   = sum(1 for r in rows if r["competitor_mentioned"])
    top_n          = sum(1 for r in rows if r["top_mention"])
    citation_n     = sum(1 for r in rows if r["citation_domain"])

    bmr = brand_n      / total
    cmr = competitor_n / total
    tmr = top_n        / total
    cs  = citation_n   / total
    gap = bmr - cmr

    # Accuracy score
    assessed = [r for r in brand_rows if r["accuracy_flag"] is not None]
    accuracy_score = (
        round(sum(1 for r in assessed if r["accuracy_flag"]) / len(assessed), 4)
        if assessed else None
    )

    # Avg mention order (Tableau dimension)
    orders = [r["mention_order"] for r in brand_rows if r["mention_order"]]
    avg_mention_order = round(sum(orders) / len(orders), 2) if orders else None

    # ── GEO Paper metrics ──────────────────────────────────────────────────

    # 1. Position-Adjusted Score (PAWC-inspired)
    pos_weights = [
        1.0 / math.log2(r["mention_order"] + 1)
        for r in brand_rows if r["mention_order"]
    ]
    position_adjusted_score = (
        round(sum(pos_weights) / brand_n, 4) if brand_n > 0 else None
    )

    # 2. Share of Voice
    sov_denom = brand_n + competitor_n
    share_of_voice = round(brand_n / sov_denom, 4) if sov_denom > 0 else None

    # 3. Sentiment Score (weighted)
    pos_s = sum(1 for r in brand_rows if r["sentiment_tone"] == "positive")
    neu_s = sum(1 for r in brand_rows if r["sentiment_tone"] == "neutral")
    sentiment_score = (
        round((pos_s * 1.0 + neu_s * 0.5) / brand_n, 4) if brand_n > 0 else None
    )

    # 4. Subjective Impression Score (7 sub-metrics)
    s1 = sentiment_score if sentiment_score is not None else 0.5

    brand_with_cite = sum(1 for r in brand_rows if r["citation_domain"])
    s2 = round(brand_with_cite / brand_n, 4) if brand_n > 0 else 0.0

    observed_types = {r["content_type"] for r in brand_rows if r["content_type"]}
    s3 = len(observed_types & _CONTENT_TYPES) / len(_CONTENT_TYPES)

    s4 = (
        max(0.0, min(1.0, 1.0 - (avg_mention_order - 1.0) / 4.0))
        if avg_mention_order else 0.0
    )

    s5 = bmr
    s6 = cs

    observed_cats = {r["topic_category"] for r in rows if r["topic_category"]}
    s7 = min(len(observed_cats) / _MAX_TOPIC_CATS, 1.0)

    subjective_impression_score = round((s1 + s2 + s3 + s4 + s5 + s6 + s7) / 7.0, 4)

    # ── Anomaly detection ──────────────────────────────────────────────────
    anomalies = []
    if bmr < 0.40:
        anomalies.append("brand_mention_rate_low")
    if gap < 0.00:
        anomalies.append("competitive_gap_negative")
    if tmr < 0.15:
        anomalies.append("top_mention_rate_low")
    if accuracy_score is not None and accuracy_score < 0.60:
        anomalies.append("accuracy_score_low")
    if position_adjusted_score is not None and position_adjusted_score < 0.50:
        anomalies.append("position_quality_low")
    if share_of_voice is not None and share_of_voice < 0.30:
        anomalies.append("share_of_voice_low")
    if sentiment_score is not None and sentiment_score < 0.40:
        anomalies.append("sentiment_below_target")
    if subjective_impression_score < 0.40:
        anomalies.append("impression_below_target")

    dates = [r["observation_date"] for r in rows if r["observation_date"]]

    return {
        "period_start":                 min(dates) if dates else "",
        "period_end":                   max(dates) if dates else "",
        "brand_mention_rate":           round(bmr, 4),
        "top_mention_rate":             round(tmr, 4),
        "citation_share":               round(cs,  4),
        "accuracy_score":               accuracy_score,
        "competitive_gap":              round(gap, 4),
        "avg_mention_order":            avg_mention_order,
        "position_adjusted_score":      position_adjusted_score,
        "share_of_voice":               share_of_voice,
        "sentiment_score":              sentiment_score,
        "subjective_impression_score":  subjective_impression_score,
        "total_observations":           total,
        "anomaly_flags":                json.dumps(anomalies),
    }


def aggregate(conn: sqlite3.Connection) -> int:
    cursor = conn.execute("""
        SELECT brand_mentioned, competitor_mentioned, top_mention,
               mention_order, citation_domain, sentiment_tone,
               content_type, topic_category, accuracy_flag,
               observation_date, platform
        FROM geo_observations
    """)
    col_names = [d[0] for d in cursor.description]
    all_rows = [dict(zip(col_names, row)) for row in cursor.fetchall()]

    if not all_rows:
        print("[3/3] No rows to aggregate.")
        return 0

    conn.execute("DELETE FROM geo_kpi_summary")
    now = datetime.utcnow().isoformat()
    written = 0

    def _insert(platform: str, rows: list[dict]) -> None:
        nonlocal written
        kpis = _compute_kpis(rows)
        if not kpis:
            return
        conn.execute("""
            INSERT INTO geo_kpi_summary (
                computed_at, period_start, period_end, platform,
                brand_mention_rate, top_mention_rate, citation_share,
                accuracy_score, competitive_gap, avg_mention_order,
                position_adjusted_score, share_of_voice,
                sentiment_score, subjective_impression_score,
                total_observations, anomaly_flags
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            now, kpis["period_start"], kpis["period_end"], platform,
            kpis["brand_mention_rate"], kpis["top_mention_rate"],
            kpis["citation_share"], kpis["accuracy_score"],
            kpis["competitive_gap"], kpis["avg_mention_order"],
            kpis["position_adjusted_score"], kpis["share_of_voice"],
            kpis["sentiment_score"], kpis["subjective_impression_score"],
            kpis["total_observations"], kpis["anomaly_flags"],
        ))
        written += 1

    # Cross-platform rollup
    _insert("all", all_rows)

    # Per-platform breakdown
    platforms = sorted(set(r["platform"] for r in all_rows))
    for p in platforms:
        _insert(p, [r for r in all_rows if r["platform"] == p])

    conn.commit()
    print(f"[3/3] Wrote {written} summary rows (1 rollup + {written-1} per-platform).")
    return written


# ── Reporting ─────────────────────────────────────────────────────────────

def print_results(conn: sqlite3.Connection) -> None:
    cursor = conn.execute("""
        SELECT platform, total_observations,
               brand_mention_rate, top_mention_rate, citation_share,
               accuracy_score, competitive_gap,
               position_adjusted_score, share_of_voice,
               sentiment_score, subjective_impression_score,
               anomaly_flags
        FROM geo_kpi_summary
        ORDER BY platform
    """)
    rows = cursor.fetchall()

    print()
    print("=" * 62)
    print("  GEO SCORING RESULTS — Marketing Insight Copilot")
    print("=" * 62)
    for r in rows:
        (platform, n, bmr, tmr, cs, acc, gap,
         pas, sov, sent, si, flags) = r
        anomalies = json.loads(flags or "[]")
        status = "🔴" if anomalies else "🟢"
        print(f"\n  Platform: {platform.upper():12s} ({n} obs)  {status}")
        print(f"  ── Original KPIs ──────────────────────────")
        print(f"  Brand Mention Rate  : {(bmr or 0)*100:5.1f}%")
        print(f"  Top Mention Rate    : {(tmr or 0)*100:5.1f}%")
        print(f"  Citation Share      : {(cs  or 0)*100:5.1f}%")
        print(f"  Accuracy Score      : {(acc or 0)*100:5.1f}%" if acc else "  Accuracy Score      :   N/A")
        print(f"  Competitive Gap     : {(gap or 0)*100:+5.1f}%")
        print(f"  ── GEO Paper KPIs (KDD 2024) ──────────────")
        print(f"  Position-Adj Score  : {(pas  or 0)*100:5.1f}%  (PAWC-inspired)")
        print(f"  Share of Voice      : {(sov  or 0)*100:5.1f}%  (brand/brand+comp)")
        print(f"  Sentiment Score     : {(sent or 0)*100:5.1f}%  (weighted)")
        print(f"  Subjective Impr.    : {(si   or 0)*100:5.1f}%  (7 sub-metrics)")
        if anomalies:
            print(f"  ⚠️  Anomalies: {', '.join(anomalies)}")
    print()
    print("=" * 62)


# ── Main ──────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print()
    print("=" * 62)
    print("  Marketing Insight Copilot — GEO Scoring Pipeline")
    print("  (stdlib-only runner — no SQLAlchemy required)")
    print("=" * 62)
    print()

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    try:
        create_tables(conn)
        ingest_csv(conn)
        aggregate(conn)
        print_results(conn)
    finally:
        conn.close()

    print(f"DB saved → {DB_PATH}")
