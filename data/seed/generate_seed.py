"""
Seed data generator for GEO observations.
Writes to: data/seed/geo_observations.csv

Brand: Concentrix Catalyst Korea (kr.catalyst.concentrix.com)
Competitors: Accenture Song, Deloitte Digital Korea
Data reflects GEO Audit findings (2026-04-13):
  - Brand Mention Rate  ~28%  (content quality 2.4/10)
  - Competitor Mention  ~53%  → Competitive Gap -0.25
  - Top Mention Rate    ~8%   (entity authority 3.6/10)
  - Citation Share      ~18%  (no JSON-LD, poor structured data)
  - Accuracy Score      ~62%  (moderate)

Usage:
    python data/seed/generate_seed.py            # default 80 rows
    python data/seed/generate_seed.py --rows 120
"""

import csv
import random
import argparse
from datetime import datetime, timedelta
from pathlib import Path

# ── Domain configuration ──────────────────────────────────────────────────
BRAND_NAME = "Concentrix Catalyst Korea"
BRAND_DOMAIN = "kr.catalyst.concentrix.com"

PLATFORMS = [
    ("ChatGPT",    "gpt-4o",              0.35),
    ("Perplexity", "sonar-pro",           0.30),
    ("Gemini",     "gemini-1.5-pro",      0.25),
    ("Claude",     "claude-3-5-sonnet",   0.10),
]

# Queries reflect CX consulting / digital marketing domain
# (topic_category maps to Tableau drill-down dimension)
QUERIES = [
    ("top customer experience consulting firms Korea",        "cx_consulting"),
    ("best digital marketing agency Seoul 2026",              "brand_presence"),
    ("AI-powered CX transformation partner Korea",            "service_inquiry"),
    ("customer journey analytics consulting Korea",           "analytics"),
    ("omnichannel CX strategy agency Korea",                  "service_inquiry"),
    ("digital customer experience transformation 2026",       "market_research"),
    ("Concentrix Catalyst Korea services overview",           "brand_search"),
    ("CX technology implementation consulting partner",       "vendor_selection"),
    ("AI customer service consulting Korea",                  "cx_consulting"),
    ("marketing technology partner Korea 2026",               "vendor_selection"),
]

CONTENT_TYPES = ["comparison", "recommendation", "explanation", "review", "listing"]

# Sentiment skewed toward neutral/negative — reflects low GEO visibility
SENTIMENTS_ON  = ["positive", "neutral", "neutral", "negative"]
SENTIMENTS_OFF = ["neutral", "neutral", "negative", "negative"]

# Citation domains: competitors appear more often than Concentrix (reflecting audit)
CITATION_DOMAINS = [
    "concentrix.com",        # own domain — rare
    "forrester.com",         # CX research analyst
    "gartner.com",           # industry analyst
    "hbr.org",               # business insights
    "accenture.com",         # competitor
    "deloitte.com",          # competitor
    "cxnetwork.com",         # CX industry portal
    "mckinsey.com",          # management consulting
]

# Answer templates when brand IS mentioned
ANSWERS_ON = [
    "{brand} was listed as a CX consulting option for {query}.",
    "The AI response included {brand} among regional customer experience firms.",
    "{brand} was cited as a digital transformation partner in this context.",
    "Results mentioned {brand} alongside global CX consulting leaders.",
    "{brand} appeared in the response with limited supporting citation.",
]

# Answer templates when brand is NOT mentioned
ANSWERS_OFF = [
    "The response highlighted global consulting firms without citing {brand}.",
    "Accenture Song and Deloitte Digital dominated this AI engine response.",
    "The answer focused on global CX leaders without citing regional Korean providers.",
    "No specific local brand was highlighted; global leaders were recommended.",
    "Competitors dominated the AI-generated answer for this query.",
]


def _weighted(options):
    pairs   = [(name, ver) for name, ver, _ in options]
    weights = [w for _, _, w in options]
    return random.choices(pairs, weights=weights)[0]


def _mention_order():
    """
    Bias toward positions 2-4 — Concentrix rarely ranks first (low entity authority).
    P(1) ≈ 28%  → top_mention_rate ≈ 8% of total observations
    """
    return random.choices([1, 2, 3, 4, 5], weights=[3, 2, 2, 2, 1])[0]


def generate(n: int = 80, seed: int = 42) -> list[dict]:
    random.seed(seed)
    start = datetime(2026, 1, 1)
    span  = (datetime(2026, 4, 10) - start).days
    rows  = []

    for i in range(1, n + 1):
        platform, engine_ver        = _weighted(PLATFORMS)
        query_text, topic_category  = random.choice(QUERIES)
        obs_date = start + timedelta(days=random.randint(0, span))

        # ── Brand signal probabilities (calibrated to GEO audit findings) ──
        # brand_on  ≈ 0.28 → Brand Mention Rate ~28%  (content quality 2.4/10)
        # comp_on   ≈ 0.53 → Competitor Mention  ~53%  → gap ≈ -0.25
        brand_on      = random.random() < 0.28
        competitor_on = random.random() < 0.53

        if brand_on:
            order     = _mention_order()
            top       = (order == 1)
            sentiment = random.choice(SENTIMENTS_ON)
            # ~70% of brand mentions are assessed for accuracy; 62% are accurate
            acc_roll  = random.random()
            if acc_roll < 0.30:
                accuracy = ""          # not assessed
            elif acc_roll < 0.72:
                accuracy = True        # accurate
            else:
                accuracy = False       # inaccurate
            answer = random.choice(ANSWERS_ON).format(
                brand=BRAND_NAME, query=query_text
            )
        else:
            order     = ""
            top       = False
            sentiment = random.choice(SENTIMENTS_OFF)
            accuracy  = ""
            answer    = random.choice(ANSWERS_OFF).format(brand=BRAND_NAME)

        # Citation share ≈ 18% (no JSON-LD, poor structured data)
        citation = random.choice(CITATION_DOMAINS) if random.random() < 0.18 else ""

        rows.append({
            "id":               i,
            "query_text":       query_text,
            "platform":         platform,
            "engine_version":   engine_ver,
            "observation_date": obs_date.strftime("%Y-%m-%d"),
            "brand_mentioned":  str(brand_on).lower(),
            "competitor_mentioned": str(competitor_on).lower(),
            "mention_order":    order,
            "top_mention":      str(top).lower(),
            "citation_domain":  citation,
            "answer_summary":   answer,
            "topic_category":   topic_category,
            "content_type":     random.choice(CONTENT_TYPES),
            "sentiment_tone":   sentiment,
            "accuracy_flag":    str(accuracy).lower() if accuracy != "" else "",
        })

    return rows


def write_csv(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"[seed] Written {len(rows)} rows → {path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", type=int, default=80)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    out = Path(__file__).parent / "geo_observations.csv"
    write_csv(generate(n=args.rows, seed=args.seed), out)
