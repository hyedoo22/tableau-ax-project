"""
dev_server.py — stdlib-only dev API server (no FastAPI/uvicorn needed).

Serves:
  GET  /health
  GET  /api/kpis?platform=all
  GET  /api/dashboard-context
  POST /api/chat/context
  POST /api/chat

Usage:
    python3 pipeline/dev_server.py
    → http://localhost:8000
"""

import json
import math
import sqlite3
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH  = BASE_DIR / "data" / "geo_copilot.db"
PORT     = 8000

# ── DB helpers ─────────────────────────────────────────────────────────────

def get_kpi_summary(platform: str = "all") -> dict | None:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute("""
            SELECT * FROM geo_kpi_summary
            WHERE platform = ?
            ORDER BY computed_at DESC LIMIT 1
        """, (platform,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_all_platforms() -> list[str]:
    conn = sqlite3.connect(str(DB_PATH))
    try:
        rows = conn.execute(
            "SELECT DISTINCT platform FROM geo_kpi_summary ORDER BY platform"
        ).fetchall()
        return [r[0] for r in rows]
    finally:
        conn.close()


def get_platform_comparison() -> dict:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute("""
            SELECT platform, brand_mention_rate, top_mention_rate,
                   citation_share, competitive_gap,
                   position_adjusted_score, share_of_voice,
                   sentiment_score, subjective_impression_score
            FROM geo_kpi_summary
            WHERE platform != 'all'
        """).fetchall()
        return {r["platform"]: dict(r) for r in rows}
    finally:
        conn.close()


# ── Response builders ──────────────────────────────────────────────────────

def build_kpis_response(platform: str = "all") -> dict:
    s = get_kpi_summary(platform)
    if not s:
        return {"kpis": [], "platform": platform, "total_observations": 0,
                "anomalies": ["no_data"], "period_start": "", "period_end": "",
                "last_updated": ""}

    def fmt(kpi_id, val, unit="%"):
        if val is None:
            return "N/A"
        if unit == "%":
            if kpi_id == "competitive_gap":
                return f"{val * 100:+.1f}%"
            return f"{val * 100:.1f}%"
        return f"{val:.2f}"

    kpi_defs = [
        # Original 5
        ("brand_mention_rate",          "Brand Mention Rate",    "%"),
        ("top_mention_rate",            "Top Mention Rate",      "%"),
        ("citation_share",              "Citation Share",        "%"),
        ("accuracy_score",              "Accuracy Score",        "%"),
        ("competitive_gap",             "Competitive Gap",       "%"),
        # GEO Paper 4 (KDD 2024)
        ("position_adjusted_score",     "Position-Adjusted Score", "%"),
        ("share_of_voice",              "Share of Voice",        "%"),
        ("sentiment_score",             "Sentiment Score",       "%"),
        ("subjective_impression_score", "Subjective Impression", "%"),
    ]

    cards = []
    for kpi_id, label, unit in kpi_defs:
        val = s.get(kpi_id)
        cards.append({
            "id":        kpi_id,
            "label":     label,
            "value":     round(val, 4) if val is not None else 0.0,
            "formatted": fmt(kpi_id, val, unit),
            "unit":      unit,
            "trend":     "flat",
            "delta":     None,
        })

    anomalies = json.loads(s.get("anomaly_flags") or "[]")
    return {
        "kpis":               cards,
        "platform":           platform,
        "period_start":       s.get("period_start", ""),
        "period_end":         s.get("period_end", ""),
        "total_observations": s.get("total_observations", 0),
        "last_updated":       s.get("computed_at", ""),
        "anomalies":          anomalies,
    }


def build_dashboard_context(platform: str = "all") -> dict:
    s = get_kpi_summary(platform)
    if not s:
        return {"active_filters": [], "summary_metrics": {}}

    anomalies = json.loads(s.get("anomaly_flags") or "[]")
    summary = {
        "brand_mention_rate":           s.get("brand_mention_rate"),
        "competitive_gap":              s.get("competitive_gap"),
        "position_adjusted_score":      s.get("position_adjusted_score"),
        "share_of_voice":               s.get("share_of_voice"),
        "sentiment_score":              s.get("sentiment_score"),
        "subjective_impression_score":  s.get("subjective_impression_score"),
        "avg_mention_order":            s.get("avg_mention_order"),
        "total_observations":           s.get("total_observations"),
    }
    return {
        "active_filters":    [],
        "selected_platform": platform,
        "selected_period":   f"{s.get('period_start')} – {s.get('period_end')}",
        "summary_metrics":   summary,
        "anomalies":         anomalies,
        "platform_comparison": get_platform_comparison(),
    }


def build_chat_context(body: dict) -> dict:
    platform = body.get("platform", "all")
    selected_kpi = body.get("selected_kpi")
    s = get_kpi_summary(platform)
    if not s:
        return {"evidence_level": "none", "kpi_snapshot": {}, "anomalies": []}

    anomalies = json.loads(s.get("anomaly_flags") or "[]")

    snapshot = {
        "brand_mention_rate":           s.get("brand_mention_rate"),
        "top_mention_rate":             s.get("top_mention_rate"),
        "citation_share":               s.get("citation_share"),
        "accuracy_score":               s.get("accuracy_score"),
        "competitive_gap":              s.get("competitive_gap"),
        "position_adjusted_score":      s.get("position_adjusted_score"),
        "share_of_voice":               s.get("share_of_voice"),
        "sentiment_score":              s.get("sentiment_score"),
        "subjective_impression_score":  s.get("subjective_impression_score"),
    }

    recommended = []
    bmr = s.get("brand_mention_rate") or 0
    gap = s.get("competitive_gap") or 0
    pas = s.get("position_adjusted_score") or 0
    sov = s.get("share_of_voice") or 0
    if bmr < 0.40:
        recommended.append("Add statistics and citations to brand content (GEO paper: +41% PAWC lift)")
    if gap < 0:
        recommended.append("Prioritize brand-differentiating content on high-competitor queries")
    if pas < 0.50:
        recommended.append("Restructure content so brand appears earlier in AI responses")
    if sov < 0.30:
        recommended.append("Expand query coverage — brand is absent in too many competitor-active prompts")

    return {
        "selected_kpi":        selected_kpi,
        "kpi_snapshot":        snapshot,
        "active_filters":      body.get("active_filters", []),
        "platform":            platform,
        "period":              f"{s.get('period_start')} – {s.get('period_end')}",
        "summary_metrics":     snapshot,
        "anomalies":           anomalies,
        "recommended_actions": recommended,
        "evidence_level":      "full" if snapshot else "none",
        "platform_comparison": get_platform_comparison(),
    }


# ── HTTP handler ──────────────────────────────────────────────────────────

class Handler(BaseHTTPRequestHandler):

    def log_message(self, fmt, *args):
        print(f"  {self.command} {self.path}  →  {args[1]}")

    def _send(self, code: int, body: dict) -> None:
        data = json.dumps(body, indent=2).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(data)

    def _read_body(self) -> dict:
        length = int(self.headers.get("Content-Length", 0))
        if length:
            return json.loads(self.rfile.read(length))
        return {}

    def do_OPTIONS(self):
        self._send(200, {})

    def do_GET(self):
        parsed  = urlparse(self.path)
        qs      = parse_qs(parsed.query)
        platform = qs.get("platform", ["all"])[0]
        path    = parsed.path.rstrip("/")

        if path == "/health":
            self._send(200, {"status": "ok", "version": "0.1.0-stdlib"})

        elif path == "/api/kpis":
            self._send(200, build_kpis_response(platform))

        elif path == "/api/dashboard-context":
            self._send(200, build_dashboard_context(platform))

        elif path == "/api/platforms":
            self._send(200, {"platforms": get_all_platforms()})

        else:
            self._send(404, {"error": f"No route: {path}"})

    def do_POST(self):
        path = self.path.rstrip("/")
        body = self._read_body()

        if path == "/api/chat/context":
            self._send(200, build_chat_context(body))

        elif path == "/api/chat":
            question = body.get("question", "")
            ctx = body.get("context") or build_chat_context({})
            snap = ctx.get("kpi_snapshot", ctx.get("summary_metrics", {}))

            def pct(v):
                return f"{(v or 0)*100:.1f}%" if v is not None else "N/A"

            answer = (
                f"Based on {ctx.get('platform','all').upper()} data "
                f"({ctx.get('period','')}):\n\n"
                f"• Brand Mention Rate: {pct(snap.get('brand_mention_rate'))} "
                f"(target ≥40%)\n"
                f"• Position-Adjusted Score: {pct(snap.get('position_adjusted_score'))} "
                f"(PAWC-inspired, KDD 2024)\n"
                f"• Share of Voice: {pct(snap.get('share_of_voice'))}\n"
                f"• Sentiment Score: {pct(snap.get('sentiment_score'))}\n"
                f"• Subjective Impression: {pct(snap.get('subjective_impression_score'))}\n"
                f"• Competitive Gap: {pct(snap.get('competitive_gap'))}\n\n"
            )
            actions = ctx.get("recommended_actions", [])
            if actions:
                answer += "Recommended actions:\n"
                for a in actions:
                    answer += f"  → {a}\n"

            self._send(200, {
                "answer": answer,
                "grounded_on": list(snap.keys()),
                "suggested_follow_ups": [
                    "Which platform has the best position-adjusted score?",
                    "Why is brand mention rate below target?",
                    "How does sentiment differ across AI engines?",
                    "What actions would improve Share of Voice?",
                ],
            })
        else:
            self._send(404, {"error": f"No route: {path}"})


# ── Entry point ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    if not DB_PATH.exists():
        print("❌ DB not found. Run: python3 pipeline/run_scoring.py first.")
        sys.exit(1)

    print()
    print("=" * 54)
    print("  Marketing Insight Copilot — Dev API Server")
    print(f"  http://localhost:{PORT}")
    print("=" * 54)
    print()
    print("  Endpoints:")
    print(f"  GET  http://localhost:{PORT}/health")
    print(f"  GET  http://localhost:{PORT}/api/kpis?platform=all")
    print(f"  GET  http://localhost:{PORT}/api/kpis?platform=Perplexity")
    print(f"  GET  http://localhost:{PORT}/api/dashboard-context")
    print(f"  GET  http://localhost:{PORT}/api/platforms")
    print(f"  POST http://localhost:{PORT}/api/chat/context")
    print(f"  POST http://localhost:{PORT}/api/chat")
    print()
    print("  Ctrl+C to stop.")
    print()

    server = HTTPServer(("0.0.0.0", PORT), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Server stopped.")
