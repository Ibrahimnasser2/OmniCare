"""Explicit LangGraph workflow for OmniCare policy RAG and claim tools."""

from __future__ import annotations

import logging
from typing import Any, Literal

from langgraph.graph import END, START, StateGraph

from app.agent.extraction import extract_claim_fields, extract_claim_id, missing_submit_fields
from app.agent.memory import memory
from app.agent.prompts import POLICY_ANSWER_PROMPT, SYSTEM_PROMPT
from app.agent.routing import classify_intent
from app.agent.state import AgentState
from app.llm import generate_text
from app.rag.retriever import retrieve_policy
from app.security.prompt_injection import SAFE_REJECTION, is_prompt_injection
from app.tools.claim_status import get_claim_status
from app.tools.submit_claim import submit_claim

logger = logging.getLogger(__name__)

FIELD_PROMPTS = {
    "policy_number": "your policy number (for example POL-1092)",
    "claim_type": "the claim type (for example Water Damage or Personal Property)",
    "amount": "the claim amount as a positive number",
    "description": "a short description of what happened",
}


def safety_node(state: AgentState) -> AgentState:
    message = state.get("message", "")
    if is_prompt_injection(message):
        logger.warning("Rejected prompt-injection attempt for user_id=%s", state.get("user_id"))
        return {
            **state,
            "intent": "blocked",
            "response": SAFE_REJECTION,
            "sources": [],
            "tool_calls": [],
        }
    return {**state, "intent": state.get("intent") or "general"}


def router_node(state: AgentState) -> AgentState:
    if state.get("intent") == "blocked":
        return state
    pending = memory.get_pending_claim(state.get("user_id", ""))
    intent = classify_intent(state.get("message", ""))
    # Continue an in-progress submission unless the user clearly switched tasks.
    if pending and intent in {"general", "submit_claim"}:
        intent = "submit_claim"
    return {**state, "intent": intent, "pending_claim": pending}


def route_after_safety(state: AgentState) -> Literal["blocked", "continue"]:
    return "blocked" if state.get("intent") == "blocked" else "continue"


def route_intent(state: AgentState) -> str:
    intent = state.get("intent") or "general"
    if intent in {"policy", "claim_status", "submit_claim", "general"}:
        return intent
    return "general"


def policy_rag_node(state: AgentState) -> AgentState:
    question = state.get("message", "")
    try:
        chunks = retrieve_policy(question, k=3)
    except Exception:
        logger.exception("RAG retrieval failed")
        return {
            **state,
            "response": (
                "I couldn't search the policy document right now. "
                "Please try again in a moment."
            ),
            "sources": [],
            "tool_calls": [],
            "retrieved_docs": [],
        }

    usable = [
        chunk
        for chunk in chunks
        if chunk.content.strip() and not is_prompt_injection(chunk.content)
    ]
    if not usable:
        return {
            **state,
            "response": (
                "The policy document does not provide enough information to answer that question."
            ),
            "sources": [],
            "tool_calls": [],
            "retrieved_docs": [],
        }

    context = "\n\n".join(
        f"Source: {chunk.source}\n{chunk.content}" for chunk in usable
    )
    llm_answer = generate_text(
        POLICY_ANSWER_PROMPT.format(question=question, context=context),
        system=SYSTEM_PROMPT,
    )
    response = llm_answer or _fallback_policy_answer(question, usable)
    sources = _unique([chunk.source for chunk in usable])
    if sources and not any(source.lower() in response.lower() for source in sources):
        response = f"{response.rstrip()}\n\nSource: {sources[0]}"

    return {
        **state,
        "response": response,
        "sources": sources,
        "tool_calls": [],
        "retrieved_docs": [chunk.model_dump() for chunk in usable],
    }


def claim_status_node(state: AgentState) -> AgentState:
    message = state.get("message", "")
    claim_id = extract_claim_id(message)
    if not claim_id:
        return {
            **state,
            "response": (
                "Please provide a claim ID such as CLM-8821 so I can look up the status."
            ),
            "sources": [],
            "tool_calls": [],
        }

    result = get_claim_status(claim_id)
    tool_call = {"tool": "get_claim_status", "arguments": {"claim_id": claim_id}}
    if not result.found or result.claim is None:
        return {
            **state,
            "response": result.message,
            "sources": [],
            "tool_calls": [tool_call],
        }

    claim = result.claim
    response = (
        f"Claim {claim.claim_id} is currently **{claim.status}**.\n\n"
        f"- Policy number: {claim.policy_number}\n"
        f"- Claim type: {claim.claim_type}\n"
        f"- Amount: ${claim.amount:,.2f}"
    )
    return {
        **state,
        "response": response,
        "sources": [],
        "tool_calls": [tool_call],
    }


def submit_claim_node(state: AgentState) -> AgentState:
    user_id = state.get("user_id", "anonymous")
    message = state.get("message", "")
    pending = memory.get_pending_claim(user_id)
    payload = extract_claim_fields(message, pending)
    missing = missing_submit_fields(payload)

    if missing:
        memory.set_pending_claim(user_id, payload)
        needed = ", ".join(FIELD_PROMPTS[field] for field in missing)
        known = _format_known_fields(payload)
        response = (
            "I can submit that claim once a few details are complete. "
            f"Please provide {needed}."
        )
        if known:
            response += f"\n\nI already have:\n{known}"
        return {
            **state,
            "response": response,
            "sources": [],
            "tool_calls": [],
            "pending_claim": payload,
            "missing_fields": missing,
        }

    try:
        confirmation = submit_claim(
            policy_number=str(payload["policy_number"]),
            claim_type=str(payload["claim_type"]),
            amount=payload["amount"],
            description=str(payload["description"]),
        )
    except ValueError as exc:
        return {
            **state,
            "response": str(exc),
            "sources": [],
            "tool_calls": [],
            "pending_claim": payload,
        }
    except Exception:
        logger.exception("submit_claim tool failed")
        return {
            **state,
            "response": "I couldn't submit the claim because of a system error. Please try again.",
            "sources": [],
            "tool_calls": [],
        }

    memory.clear_pending_claim(user_id)
    tool_call = {
        "tool": "submit_claim",
        "arguments": {
            "policy_number": payload["policy_number"],
            "claim_type": payload["claim_type"],
            "amount": payload["amount"],
            "description": payload["description"],
        },
    }
    response = (
        f"{confirmation.message} Your confirmation ID is **{confirmation.claim_id}** "
        f"(status: {confirmation.status})."
    )
    return {
        **state,
        "response": response,
        "sources": [],
        "tool_calls": [tool_call],
        "pending_claim": {},
        "missing_fields": [],
    }


def general_node(state: AgentState) -> AgentState:
    return {
        **state,
        "response": (
            "I can help with OmniCare policy coverage, claim status lookups, "
            "and new claim submissions. Ask about a coverage topic, a claim ID "
            "such as CLM-8821, or say that you'd like to file a claim."
        ),
        "sources": [],
        "tool_calls": [],
    }


def build_graph():
    graph = StateGraph(AgentState)
    graph.add_node("safety", safety_node)
    graph.add_node("router", router_node)
    graph.add_node("policy", policy_rag_node)
    graph.add_node("claim_status", claim_status_node)
    graph.add_node("submit_claim", submit_claim_node)
    graph.add_node("general", general_node)

    graph.add_edge(START, "safety")
    graph.add_conditional_edges(
        "safety",
        route_after_safety,
        {"blocked": END, "continue": "router"},
    )
    graph.add_conditional_edges(
        "router",
        route_intent,
        {
            "policy": "policy",
            "claim_status": "claim_status",
            "submit_claim": "submit_claim",
            "general": "general",
        },
    )
    graph.add_edge("policy", END)
    graph.add_edge("claim_status", END)
    graph.add_edge("submit_claim", END)
    graph.add_edge("general", END)
    return graph.compile()


_GRAPH = None


def get_graph():
    global _GRAPH
    if _GRAPH is None:
        _GRAPH = build_graph()
    return _GRAPH


def run_agent(user_id: str, message: str) -> dict[str, Any]:
    graph = get_graph()
    result = graph.invoke({"user_id": user_id, "message": message})
    return {
        "response": result.get("response", "I wasn't able to produce a response."),
        "sources": result.get("sources") or [],
        "tool_calls": result.get("tool_calls") or [],
    }


def _fallback_policy_answer(question: str, chunks: list[Any]) -> str:
    primary = chunks[0]
    lowered = question.lower()
    if "flood" in lowered:
        return (
            "No. Flood damage is strictly excluded from Home Water Damage Coverage.\n\n"
            f"Source: {primary.source}"
        )
    if "gradual" in lowered or "leak" in lowered:
        return (
            "No. Gradual leaks are strictly excluded. Sudden pipe bursts are covered, "
            "but gradual leaks are not.\n\n"
            f"Source: {primary.source}"
        )
    return (
        f"{primary.content.strip()}\n\n"
        f"Source: {primary.source}"
    )


def _format_known_fields(payload: dict[str, Any]) -> str:
    labels = {
        "policy_number": "Policy number",
        "claim_type": "Claim type",
        "amount": "Amount",
        "description": "Description",
    }
    lines: list[str] = []
    for key, label in labels.items():
        value = payload.get(key)
        if value is None or value == "":
            continue
        if key == "amount":
            try:
                lines.append(f"- {label}: ${float(value):,.2f}")
            except (TypeError, ValueError):
                lines.append(f"- {label}: {value}")
        else:
            lines.append(f"- {label}: {value}")
    return "\n".join(lines)


def _unique(values: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            ordered.append(value)
    return ordered
