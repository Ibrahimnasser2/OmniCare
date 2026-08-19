"""Deterministic intent routing for the LangGraph workflow."""

from __future__ import annotations

import re

from app.agent.state import Intent

CLAIM_ID_RE = re.compile(r"\bCLM-\d+\b", re.IGNORECASE)

_STATUS_HINTS = (
    "status",
    "check claim",
    "look up claim",
    "lookup claim",
    "where is claim",
    "update on claim",
    "claim id",
)

_SUBMIT_HINTS = (
    "submit a claim",
    "submit claim",
    "file a claim",
    "file claim",
    "new claim",
    "open a claim",
    "i want to submit",
    "i need to file",
    "i'd like to submit",
    "i would like to submit",
    "make a claim",
    "start a claim",
)

_POLICY_HINTS = (
    "cover",
    "coverage",
    "covered",
    "policy",
    "deductible",
    "excluded",
    "exclusion",
    "water damage",
    "pipe burst",
    "flood",
    "electronics",
    "jewelry",
    "furniture",
    "personal property",
    "appraisal",
    "limit",
)


def classify_intent(message: str) -> Intent:
    text = (message or "").strip().lower()
    if not text:
        return "general"

    has_claim_id = bool(CLAIM_ID_RE.search(message or ""))
    submit_score = sum(1 for hint in _SUBMIT_HINTS if hint in text)
    status_score = sum(1 for hint in _STATUS_HINTS if hint in text)
    policy_score = sum(1 for hint in _POLICY_HINTS if hint in text)

    if has_claim_id and submit_score == 0:
        return "claim_status"
    if submit_score > 0 and not has_claim_id:
        return "submit_claim"
    if status_score > 0:
        return "claim_status"
    if policy_score > 0:
        return "policy"
    if has_claim_id:
        return "claim_status"
    if "claim" in text and any(word in text for word in ("submit", "file", "new", "open", "want")):
        return "submit_claim"
    if "claim" in text:
        return "claim_status"
    return "policy" if policy_score >= status_score else "general"
