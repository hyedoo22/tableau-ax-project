"""
FastAPI application entry point.

Run (from backend/ directory):
    uvicorn app.main:app --reload --port 8000

API docs:
    http://localhost:8000/docs    (Swagger UI)
    http://localhost:8000/redoc   (ReDoc)
"""

import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from app.routers import kpis, dashboard, chat

load_dotenv()

ALLOWED_ORIGINS = [
    o.strip()
    for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(",")
]

app = FastAPI(
    title="Marketing Insight Copilot — GEO API",
    description=(
        "KPI delivery, dashboard context, and AI chat for GEO analytics. "
        "Run the data pipeline first: python -m pipeline.run_pipeline"
    ),
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(kpis.router,       prefix="/api", tags=["kpis"])
app.include_router(dashboard.router,  prefix="/api", tags=["dashboard"])
app.include_router(chat.router,       prefix="/api", tags=["chat"])


@app.get("/health", tags=["system"])
async def health():
    """Liveness check — returns 200 if server is running."""
    return {"status": "ok", "version": "0.1.0"}
