"""Chat endpoint that runs the LangGraph agent."""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException

from app.agent.graph import run_agent
from app.models.schemas import ChatRequest, ChatResponse, ToolCallRecord
from app.security.prompt_injection import SAFE_REJECTION, is_prompt_injection

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    if is_prompt_injection(request.message):
        return ChatResponse(response=SAFE_REJECTION, sources=[], tool_calls=[])

    try:
        result = run_agent(user_id=request.user_id, message=request.message)
    except Exception:
        logger.exception("Agent failed for user_id=%s", request.user_id)
        raise HTTPException(
            status_code=500,
            detail="The assistant could not complete that request. Please try again.",
        ) from None

    tool_calls = [
        ToolCallRecord(tool=item.get("tool", "unknown"), arguments=item.get("arguments") or {})
        for item in result.get("tool_calls") or []
        if isinstance(item, dict)
    ]
    return ChatResponse(
        response=str(result.get("response") or ""),
        sources=list(result.get("sources") or []),
        tool_calls=tool_calls,
    )
