"""
POST /api/chat/context  — assemble and return structured AI context
POST /api/chat          — answer a question using AI context
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db import get_db
from app.models.schemas import (
    AiContext, ChatContextRequest,
    ChatRequest, ChatResponse,
)
from app.services.context_assembler import assemble_context
from app.services.llm_service import generate_answer

router = APIRouter()


@router.post("/chat/context", response_model=AiContext)
def build_context(
    request: ChatContextRequest,
    db: Session = Depends(get_db),
):
    """
    Assemble and return the AI context object.
    Frontend can call this before submitting a question to pre-load context.
    """
    return assemble_context(db, request)


@router.post("/chat", response_model=ChatResponse)
def chat(
    request: ChatRequest,
    db: Session = Depends(get_db),
):
    """
    Accept a natural language question + optional pre-assembled context.
    Context is assembled on the fly if not provided by the client.
    """
    context = request.context
    if context is None:
        context = assemble_context(db, ChatContextRequest(platform="all"))

    result = generate_answer(question=request.question, context=context)

    return ChatResponse(
        answer=result["answer"],
        grounded_on=result.get("grounded_on", []),
        suggested_follow_ups=result.get("suggested_follow_ups", []),
        session_id=request.session_id or "session-001",
    )
