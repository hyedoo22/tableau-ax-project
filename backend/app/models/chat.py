"""
Pydantic models for the chat API.
These define the request/response schema for POST /api/chat.
"""

from pydantic import BaseModel
from typing import Optional, Any


class ChatRequest(BaseModel):
    """User's chat request payload."""
    question: str
    session_id: Optional[str] = None  # For future multi-turn conversation support


class FilterInstruction(BaseModel):
    """
    Instruction to apply a filter/action on the Tableau dashboard.
    Future: this will be consumed by the Tableau Embedding API.
    """
    field: str        # Tableau dimension/measure name (e.g., "Region", "Category")
    value: Any        # Filter value (e.g., "West", "Technology")
    action: str       # Action type: "filter" | "highlight" | "change_view"


class ChatResponse(BaseModel):
    """AI chat response including intent, optional filter instruction, and natural language answer."""
    intent: str                                       # Detected intent (e.g., "filter_by_region")
    filter_instruction: Optional[FilterInstruction] = None  # Dashboard action, if applicable
    answer: str                                       # Natural language answer to display in chat
    session_id: Optional[str] = None                  # Echo back for session tracking
