# Marketing Insight Copilot

A GEO (Generative Engine Optimization) analytics dashboard with an embedded Tableau
view and a context-aware AI chat assistant. Built as an internal PoC for demonstrating
AI-augmented analytics workflows.

---

## What it does

Tracks how a brand appears across AI-powered search engines (ChatGPT, Perplexity,
Gemini, Claude) and surfaces insights through three distinct layers:

| Layer | Role | Component |
|---|---|---|
| **KPI Bar** | Summary — 5 headline metrics with anomaly alerts | Top of page |
| **Dashboard** | Evidence — drill-down charts, filter controls | Center/left |
| **AI Chat** | Interpretation — grounded answers, recommendations | Right panel |

The AI assistant answers only from real data — KPI snapshot, trend deltas,
platform comparison, and detected anomalies — never from generic LLM knowledge.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│  Browser  (Next.js 14 · TypeScript · Tailwind CSS)              │
│                                                                 │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │  KPI Bar — 5 cards (anomaly dot · trend arrow · delta)    │  │
│  ├───────────────────────────────┬───────────────────────────┤  │
│  │                               │                           │  │
│  │  Tableau Embed (left 2/3)     │  AI Chat Panel (right 1/3)│  │
│  │                               │                           │  │
│  │  • MockDashboard (no URL)     │  • Context strip          │  │
│  │    HBar + Sparkline charts    │  • KPI-specific chips     │  │
│  │    Platform / Topic filters   │  • Grounded answers       │  │
│  │                               │  • Follow-up suggestions  │  │
│  │  • <tableau-viz> (URL set)    │                           │  │
│  │    Embedding API v3 events    │                           │  │
│  │    firstinteractive           │                           │  │
│  │    filterchanged              │                           │  │
│  │    markselectionchanged       │                           │  │
│  └───────────────────────────────┴───────────────────────────┘  │
└──────────────────────────┬──────────────────────────────────────┘
                           │  REST / JSON  (CORS)
┌──────────────────────────▼──────────────────────────────────────┐
│  FastAPI Backend  (port 8000)                                   │
│                                                                 │
│  GET  /api/kpis              ← 5 KPI cards + anomaly flags      │
│  GET  /api/dashboard-context ← Tableau URL + filter state       │
│  POST /api/chat/context      ← assemble AiContext from DB       │
│  POST /api/chat              ← grounded AI answer               │
│                                                                 │
│  ┌──────────────┐  ┌─────────────────────┐  ┌───────────────┐  │
│  │  kpi_service │  │  context_assembler  │  │  llm_service  │  │
│  │              │  │  • KPI snapshot     │  │  + prompt_    │  │
│  │  5 KPI cards │  │  • trend deltas     │  │    builder    │  │
│  │  + formatting│  │  • platform compare │  │               │  │
│  │  + anomalies │  │  • KPI narratives   │  │  mock / GPT-4o│  │
│  └──────┬───────┘  │  • evidence level   │  │  / Claude     │  │
│         └──────────┴──────────┬──────────┴──┘               │  │
│                               │                              │  │
│  ┌────────────────────────────▼─────────────────────────┐   │  │
│  │  SQLite  data/geo_copilot.db                         │   │  │
│  │  • geo_observations   (one row per AI engine query)  │   │  │
│  │  • geo_kpi_summary    (aggregated per platform)      │   │  │
│  └──────────────────────────────────────────────────────┘   │  │
└──────────────────────────┬──────────────────────────────────────┘
                           │  Python (run once, or on new data)
┌──────────────────────────▼──────────────────────────────────────┐
│  Data Pipeline                                                  │
│                                                                 │
│  data/seed/geo_observations.csv                                 │
│      ↓ ingest.py   — CSV/JSON → geo_observations                │
│      ↓ normalize.py — fix casing, clamp values, flag gaps       │
│      ↓ aggregate.py — compute 5 KPIs + anomalies per platform   │
│      → geo_kpi_summary (5 platforms × 1 row each)              │
└─────────────────────────────────────────────────────────────────┘
```

### AI context flow

Every chat question goes through a two-step grounding process:

```
1. POST /api/chat/context
   { platform, selected_kpi, active_filters }
        ↓
   context_assembler.py
   • fetches latest KPI summary for selected platform
   • computes trend deltas vs. all-platform baseline
   • builds per-platform comparison table
   • generates per-KPI status + insight narrative
   • embeds real values into recommended action text
        ↓
   AiContext {
     kpi_snapshot, kpi_narratives, trend_deltas,
     platform_comparison, anomalies,
     recommended_actions, evidence_level
   }

2. POST /api/chat  { question, context: AiContext }
        ↓
   llm_service.py
   • mock mode:  keyword-routed templates using AiContext values
   • openai:     GPT-4o with system prompt from prompt_builder.py
   • anthropic:  Claude with same prompt
        ↓
   { answer, grounded_on, suggested_follow_ups }
```

---

## File tree

```
Tableau AX Project/
├── .env.example                     # Copy to .env for backend
├── .gitignore
├── README.md
│
├── data/
│   └── seed/
│       └── generate_seed.py         # Generates 80-row demo CSV
│
├── pipeline/                        # Standalone data pipeline
│   ├── ingest.py                    # CSV/JSON → geo_observations
│   ├── normalize.py                 # Data quality fixes
│   ├── aggregate.py                 # KPI computation (_kpis() — pure function)
│   └── run_pipeline.py              # Entry point: runs all 5 steps
│
├── backend/
│   ├── requirements.txt
│   ├── conftest.py                  # pytest fixtures (in-memory DB)
│   ├── app/
│   │   ├── main.py                  # FastAPI app, CORS, router includes
│   │   ├── db.py                    # SQLAlchemy engine + session
│   │   ├── models/
│   │   │   ├── orm.py               # GeoObservation, GeoKpiSummary tables
│   │   │   └── schemas.py           # Pydantic request/response schemas
│   │   ├── routers/
│   │   │   ├── kpis.py              # GET /api/kpis
│   │   │   ├── dashboard.py         # GET /api/dashboard-context
│   │   │   └── chat.py              # POST /api/chat/context, POST /api/chat
│   │   └── services/
│   │       ├── kpi_service.py       # KPI card formatting + anomaly labels
│   │       ├── context_assembler.py # AiContext assembly (deltas, narratives)
│   │       ├── prompt_builder.py    # LLM system prompt + context block
│   │       └── llm_service.py       # mock / OpenAI / Anthropic dispatch
│   └── tests/
│       ├── test_kpis.py             # KPI API + dashboard-context tests
│       ├── test_chat.py             # Chat endpoint smoke tests
│       ├── test_aggregation.py      # 36 pure unit tests for _kpis()
│       └── test_context_orchestration.py  # 64 tests: assembler, prompt, mock LLM, API
│
└── frontend/
    ├── .env.local.example           # Copy to .env.local for frontend
    ├── next.config.mjs
    ├── tailwind.config.ts
    ├── package.json
    └── src/
        ├── app/
        │   ├── layout.tsx
        │   ├── page.tsx             # Root layout: state wiring for all 3 panels
        │   └── globals.css
        ├── components/
        │   ├── kpi/
        │   │   ├── KpiCard.tsx      # Single KPI card (anomaly dot, trend arrow)
        │   │   └── KpiBar.tsx       # 5-card row with anomaly badge
        │   ├── tableau/
        │   │   ├── TableauEmbed.tsx # Embedding API v3 wrapper + event hooks
        │   │   └── MockDashboard.tsx # Interactive mock (HBar, Sparkline charts)
        │   └── chat/
        │       ├── ChatPanel.tsx    # Full chat UI (context strip, chips, input)
        │       ├── ChatMessage.tsx  # Single message bubble with grounding tags
        │       └── SuggestedChips.tsx # Clickable prompt chips
        ├── hooks/
        │   ├── useKpis.ts           # Fetches KPI data, auto-refreshes 60s
        │   └── useTableauContext.ts # Manages Tableau viz state (filters, marks)
        ├── lib/
        │   └── api.ts               # Typed fetch client for all endpoints
        └── types/
            └── index.ts             # Shared TypeScript types (mirrors schemas.py)
```

---

## Quick start

### Prerequisites

| Tool | Version | Install |
|---|---|---|
| Python | 3.10+ | python.org |
| Node.js | 18+ | nodejs.org |
| Git | any | git-scm.com |

### 1. Clone and configure

```bash
git clone <your-repo-url>
cd "Tableau AX Project"

# Backend env
cp .env.example .env

# Frontend env
cp frontend/.env.local.example frontend/.env.local
```

### 2. Install Python dependencies

```bash
cd backend
pip install -r requirements.txt
cd ..
```

### 3. Run the data pipeline

```bash
# From project root
python -m pipeline.run_pipeline
```

Expected output:
```
====================================================
  Marketing Insight Copilot — GEO Pipeline
====================================================
[1/5] Creating database tables...      Done.
[2/5] Checking seed data...            Generating seed data...
[3/5] Ingesting CSV...                 Inserted 80 rows.
[4/5] Normalizing...                   Checked 80, fixed N rows.
[5/5] Aggregating KPIs...              Written 5 summary rows.
====================================================
  Pipeline complete. DB ready at data/geo_copilot.db
====================================================
```

### 4. Start the backend

```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

Verify: `http://localhost:8000/health` → `{"status":"ok","version":"0.1.0"}`
API docs: `http://localhost:8000/docs`

### 5. Start the frontend

```bash
cd frontend
npm install      # first time only
npm run dev
```

### 6. Open the app

`http://localhost:3000`

---

## Demo walkthrough

### Step 1 — Land on the dashboard

The app loads with the All Platforms view. The KPI bar shows 5 cards:
- **Brand Mention Rate** — how often the brand appears in AI responses
- **Top Mention Rate** — how often it appears first
- **Citation Share** — how often a brand URL is cited
- **Accuracy Score** — how accurately the brand is described (N/A if unassessed)
- **Competitive Gap** — brand minus competitor mention rate (green = leading)

Cards with an amber dot have active anomalies detected by the pipeline.

### Step 2 — Switch platform

Use the **Platform** dropdown (top-right) to switch between ChatGPT, Perplexity,
Gemini, and Claude. KPI values re-fetch and the anomaly indicators update.

Try **Perplexity** — it has 3 active anomalies in the seed data (low brand mention
rate, negative competitive gap, low top mention rate).

### Step 3 — Select a KPI card

Click any KPI card to focus it. The card highlights and the AI chat panel updates:
- The **context strip** shows which KPI and platform are in scope
- The **suggestion chips** switch to questions relevant to that KPI
  (e.g. clicking "Competitive Gap" shows "Who is outpacing us?")
- All subsequent AI answers are grounded in that KPI's data

Click again to deselect.

### Step 4 — Use the mock dashboard

The center panel shows the **MockDashboard** (active when no Tableau URL is set).
- Use the **Platform** or **Topic** dropdowns in the filter bar
- Click any horizontal bar in the charts to filter to that item
- Applied filters appear as blue pills and flow into the AI chat context strip

### Step 5 — Ask the AI assistant

Type a question or click a chip. The AI:
1. Calls `POST /api/chat/context` to assemble a fresh grounded context
2. Sends context + question to `POST /api/chat`
3. Returns an answer that cites exact metric values from the DB

Good questions to try:
- *"Give me a GEO performance summary"*
- *"Are there any anomalies or alerts?"* (try with Perplexity selected)
- *"How does our competitive gap compare across platforms?"*
- *"What actions should I take to improve brand mentions?"*
- *"What is the accuracy score?"* (shows N/A handling for Perplexity)

Each AI response shows **grounding tags** (small grey chips below the answer)
listing which KPI fields were cited. Follow-up chips change based on context.

### Step 6 — Wire a real Tableau dashboard

When you have access to a Tableau server:

1. Add to `frontend/.env.local`:
   ```
   NEXT_PUBLIC_TABLEAU_VIEW_URL=https://your-server.com/views/WorkbookName/ViewName
   ```

2. Add the Embedding API v3 script to `frontend/src/app/layout.tsx`:
   ```html
   <script type="module"
     src="https://your-server.com/javascripts/api/tableau.embedding.3.latest.min.js"
   />
   ```

3. Restart the frontend. The MockDashboard is replaced by the live `<tableau-viz>` embed.
   Filter changes and mark selections inside Tableau automatically update the AI chat context.

### Step 7 — Switch to a real LLM

Edit `.env`:
```
LLM_MODE=openai
OPENAI_API_KEY=sk-...
```

Restart the backend. All chat answers now go through GPT-4o using the structured
system prompt from `backend/app/services/prompt_builder.py`.

Use `LLM_MODE=anthropic` + `ANTHROPIC_API_KEY` for Claude instead.

---

## Running tests

```bash
cd backend
python -m pytest -v
```

| Test file | Coverage |
|---|---|
| `test_aggregation.py` | 36 pure unit tests for `_kpis()` — all 5 KPI formulas, anomaly detection, edge cases |
| `test_kpis.py` | KPI API response shape, platform filtering, anomaly flags, formatted values |
| `test_chat.py` | Chat endpoint smoke tests, context assembly, prebuilt context |
| `test_context_orchestration.py` | 64 tests: assembler (deltas, narratives, comparisons), prompt builder, mock LLM, API endpoints |

Total: **125 tests, 0 failures**.

---

## Configuration reference

### Backend `.env`

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./data/geo_copilot.db` | SQLAlchemy connection string |
| `ALLOWED_ORIGINS` | `http://localhost:3000` | CORS allowed origins (comma-separated) |
| `LLM_MODE` | `mock` | `mock` \| `openai` \| `anthropic` |
| `OPENAI_API_KEY` | — | Required when `LLM_MODE=openai` |
| `OPENAI_MODEL` | `gpt-4o` | Override model |
| `ANTHROPIC_API_KEY` | — | Required when `LLM_MODE=anthropic` |
| `ANTHROPIC_MODEL` | `claude-sonnet-4-6` | Override model |
| `TABLEAU_VIEW_URL` | — | Exposed at `GET /api/dashboard-context` |

### Frontend `.env.local`

| Variable | Default | Description |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Backend base URL |
| `NEXT_PUBLIC_TABLEAU_VIEW_URL` | — | Activates real Tableau embed |

---

## Known limitations

| Area | Limitation |
|---|---|
| **Data freshness** | Pipeline is batch-only — no streaming ingestion. Re-run manually when new data arrives. |
| **Single period** | `geo_kpi_summary` stores one row per platform; no historical period comparison (trend arrows use static seed deltas). |
| **Mock LLM** | Keyword routing covers ~10 question types. Unexpected phrasings fall back to a generic summary. |
| **Auth** | Tableau Connected App JWT is stubbed — the `token` prop on `<tableau-viz>` is wired but the signing service is not implemented. |
| **Database** | SQLite is single-writer. Replace with PostgreSQL before any multi-user deployment. |
| **Accuracy Score** | Requires `accuracy_flag` to be set by a human or automated evaluator during ingestion. Seed data has values; real ingestion pipelines may not. |
| **Platform list** | Hard-coded to 4 platforms. Adding a fifth requires updating `VALID_PLATFORMS` in `kpis.py` and `PLATFORMS` in `page.tsx`. |
| **No auth on API** | Backend endpoints are open. Add JWT middleware or API key auth before any external deployment. |

---

## Recommended next improvements

### Short-term (before wider demo)
- **Historical trend rows**: store one summary row per (platform, week) so trend arrows reflect real week-over-week deltas instead of seed placeholders
- **Ingestion adapter**: build a thin adapter for one real GEO data source (e.g. a structured prompt/response CSV exported from an internal evaluation tool)
- **LLM go-live**: set `LLM_MODE=anthropic`, confirm prompt grounding holds with real Claude responses, adjust `_ROLE_BLOCK` wording if needed
- **Tableau Connected App JWT**: implement the 3-minute token signing service so the embed works without server-side trust

### Medium-term (production readiness)
- **PostgreSQL**: swap `DATABASE_URL` — SQLAlchemy ORM works unchanged
- **Scheduled pipeline**: add a cron or Airflow DAG to run `pipeline.run_pipeline` on a schedule
- **API auth**: add FastAPI `HTTPBearer` dependency + verify tokens against an identity provider
- **Multi-period schema**: add a `period_label` column to `geo_kpi_summary` and a date range picker to the frontend
- **Topic/content-type drill-down**: surface `topic_category` and `content_type` breakdowns in the mock dashboard and wire them into AI context filters

### Longer-term (platform evolution)
- **Streaming chat**: switch to FastAPI `StreamingResponse` + `useEventSource` hook for real-time token streaming
- **Conversation memory**: store `session_id` turns in a `chat_sessions` table so the AI can reference prior exchanges
- **Anomaly alerting**: email/Slack webhook when pipeline detects new anomaly flags
- **Competitive entity extraction**: NLP pass on `answer_summary` to auto-detect competitor names without manual flagging
- **Tableau writeback**: use Tableau Extensions API to push AI-suggested filter changes back into the workbook
