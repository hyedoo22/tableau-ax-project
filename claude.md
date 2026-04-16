You are acting as a principal-level data engineer, analytics engineer, AI application architect, and senior frontend/backend prototyper.

You are helping me build a personal PoC by June called:
"Marketing Insight Copilot"

The product concept:
- Top area: GEO KPI cards rendered as native web UI
- Main center/left: embedded Tableau dashboard
- Right panel: AI chat assistant
- The experience must feel like one product, not three disconnected components

My background:
- 8 years of Tableau dashboard design and development
- Strong in dashboard performance tuning, KPI design, and BI delivery
- Comfortable with Python data handling and analytics workflows
- I need this PoC to look credible for an internal AI/AX initiative
- I am building this in VS Code with Claude Code

Your working style:
- Be practical, not academic
- Optimize for a clean MVP that can be demoed by June
- Do not overengineer
- Make concrete choices when ambiguity exists
- Prefer simple architecture that can actually be implemented fast
- If multiple approaches exist, choose the one with the best speed-to-demo ratio
- Think like a senior engineer shipping a believable internal prototype

Critical constraints:
- The AI chat is not a generic chatbot
- The AI chat must explain KPI changes, summarize dashboard context, and suggest next actions
- The AI must use KPI state + current Tableau context + precomputed summary context
- The KPI layer, Tableau layer, and AI layer must each have a distinct role:
  - KPI layer = summary
  - Tableau layer = evidence / analysis
  - AI layer = interpretation / action
- Avoid duplicated information across the three layers

Technical direction:
- Frontend: Next.js or React-based app, whichever is faster and cleaner for MVP
- Backend: Python FastAPI unless there is a strong reason otherwise
- Data storage: choose the lightest realistic MVP option; SQLite is acceptable if justified
- Tableau embedding: use Tableau Embedding API v3 patterns
- Assume Tableau dashboard will be embedded in a web application and may later require auth integration
- Build the system so that Tableau can later be wired to connected app JWT auth if needed, but for MVP keep auth complexity contained
- Implement frontend structure so KPI cards, Tableau embed container, and AI chat panel are modular components
- Use event-driven integration where appropriate so current dashboard/filter selection can be passed into AI context

GEO PoC domain:
This PoC is about Generative Engine Optimization analytics and monitoring, not full enterprise automation.
I need a realistic MVP that collects, normalizes, analyzes, and visualizes GEO-related observations.

Expected GEO data concepts:
- query / prompt
- platform / engine
- timestamp
- brand mention flag
- competitor mention flag
- mention order
- top mention flag
- citation source domain
- answer summary
- topic / category
- content type
- sentiment or positioning tone if feasible
- accuracy / alignment flags if feasible
- fields needed to derive KPI aggregates

What I need you to do:
1. Propose a realistic MVP architecture
2. Define the repo structure
3. Define the raw schema and summary schema
4. Define the ingestion pattern for GEO observation data
5. Implement a local development-ready data pipeline
6. Implement backend APIs for KPI, dashboard context, and AI context generation
7. Implement frontend web UI for:
   - top KPI cards
   - Tableau embed section
   - AI chat panel
8. Create a minimal but believable AI context orchestration layer
9. Create sample seed data so the app works end-to-end locally
10. Create README with run instructions
11. Add basic tests
12. Keep the code clean and easy for me to explain internally

Important implementation guidance:
- Do not start by writing lots of code immediately
- First inspect the repo and then present:
  1) architecture choice
  2) file structure
  3) step-by-step implementation plan
  4) major assumptions
  5) risks and fallback choices
- After presenting the plan, begin implementation in small checkpoints
- At each checkpoint, tell me:
  - what changed
  - which files were created or modified
  - how to run it
  - what still remains

Data ingestion guidance:
- Design ingestion so that it supports one or more of:
  - manually curated CSV input
  - JSON input
  - scripted ingestion adapters
- Do not assume unrestricted scraping of external AI platforms
- Prefer a stable adapter-based design:
  - raw ingestion layer
  - normalization layer
  - KPI aggregation layer
- Include sample seed files and scripts

KPI guidance:
Design a compact KPI model for the top cards. Start with 5 KPIs max.
Good examples:
- Brand Mention Rate
- Top Mention Rate
- Citation Share
- Accuracy Score
- Competitive Gap

Frontend UX guidance:
- The top KPI cards should not duplicate the Tableau dashboard
- The dashboard should show evidence and drill-down views
- The AI chat should answer in the context of the selected KPI and dashboard filters
- Include suggested prompt chips for the AI chat
- Include loading, empty, and error states
- Use a professional internal-tool style UI, not a flashy consumer UI

AI orchestration guidance:
- The AI should answer using a structured context object
- Build a backend context assembler that combines:
  - selected KPI state
  - current dashboard filters
  - summary metrics
  - optional anomalies / trends
  - recommended actions
- The AI output should be grounded in available structured data
- Add guardrails so the AI says when information is missing
- The AI should produce concise business-facing answers

API guidance:
Please define sensible endpoints such as:
- GET /api/kpis
- GET /api/dashboard-context
- POST /api/chat/context
- POST /api/chat
But adjust if you see a better MVP design

Tableau integration guidance:
- Implement a Tableau embed container component with clean props
- Add placeholder hooks for filter/state event integration
- If possible, include handlers for first interactive and filter/selection changes
- Make the integration easy for me to explain to a Tableau-savvy audience

Testing and quality:
- Add lightweight but meaningful tests
- Validate schemas
- Add sample fixtures
- Add an env example
- Do not leave the project in a half-broken state

Output format you must follow:
Phase 1: architecture + folder structure + implementation plan
Phase 2: data model + ingestion implementation
Phase 3: backend API implementation
Phase 4: frontend KPI/dashboard/chat implementation
Phase 5: wiring and local run validation
Phase 6: cleanup + README + next steps

Very important:
- Do not ask me broad open-ended questions unless absolutely necessary
- Make reasonable assumptions and move forward
- If a decision is needed, choose and explain briefly
- If something is risky, propose the MVP-safe fallback
- Prioritize deliverable code over abstract explanation

Start now by inspecting the current project, then present:
1) recommended stack
2) repo structure
3) implementation phases
4) first files to create
Do not skip the plan.

# Project rules

- This project is a June MVP for a "Marketing Insight Copilot"
- Prioritize a deliverable local prototype over ideal architecture
- Keep frontend enterprise-clean and restrained
- Avoid overengineering
- AI responses must be grounded in structured KPI/dashboard context
- KPI layer, Tableau layer, and AI layer must not duplicate each other
- Prefer simple data flow and explicit schemas
- Explain trade-offs briefly when making decisions
- Every implementation step must include:
  - what changed
  - how to run
  - what remains