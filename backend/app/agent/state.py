"""LangGraph agent state."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

Intent = Literal["policy", "claim_status", "submit_claim", "blocked", "general"]


class AgentState(TypedDict, total=False):
    user_id: str
    message: str
    intent: Intent
    response: str
    sources: list[str]
    tool_calls: list[dict[str, Any]]
    retrieved_docs: list[dict[str, Any]]
    pending_claim: dict[str, Any]
    missing_fields: list[str]
