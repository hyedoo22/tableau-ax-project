"""
FastAPI application entry point.

Run with:
    uvicorn app.main:app --reload --port 8000

API docs available at:
    http://localhost:8000/docs   (Swagger UI)
    http://localhost:8000/redoc  (ReDoc)
"""

import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from app.routers import chat

# Load environment variables from .env file
load_dotenv()

# Parse allowed origins from env (comma-separated)
_raw_origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000")
ALLOWED_ORIGINS = [o.strip() for o in _raw_origins.split(",")]

app = FastAPI(
    title="Tableau AI Chat API",
    description="Backend for the Tableau + AI Chat POC. Handles intent detection and dashboard filter instructions.",
    version="0.1.0",
)

# -------------------------------------------------------------------
# CORS Middleware
# Allow the Next.js dev server to call this API.
# In production, restrict ALLOWED_ORIGINS to your actual domain.
# -------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -------------------------------------------------------------------
# Routers
# -------------------------------------------------------------------
app.include_router(chat.router, prefix="/api", tags=["chat"])


# -------------------------------------------------------------------
# Health check
# -------------------------------------------------------------------
@app.get("/health", tags=["system"])
async def health():
    """Simple health check endpoint. Returns 200 if the server is running."""
    return {"status": "ok", "version": "0.1.0"}
