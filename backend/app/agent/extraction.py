"""Extract structured claim fields from free-text user messages."""

from __future__ import annotations

import re
from typing import Any

POLICY_RE = re.compile(r"\bPOL-\d+\b", re.IGNORECASE)
CLAIM_ID_RE = re.compile(r"\bCLM-\d+\b", re.IGNORECASE)
CURRENCY_AMOUNT_RE = re.compile(r"\$\s*(\d+(?:,\d{3})*(?:\.\d{1,2})?)", re.IGNORECASE)
WORDS_AMOUNT_RE = re.compile(r"\b(\d+(?:,\d{3})*(?:\.\d{1,2})?)\s*(?:dollars|usd)\b", re.IGNORECASE)

CLAIM_TYPE_MAP = (
    (("water", "pipe", "burst", "leak", "flood"), "Water Damage"),
    (("personal property", "electronics", "jewelry", "furniture", "theft"), "Personal Property"),
)


def extract_claim_id(message: str) -> str | None:
    match = CLAIM_ID_RE.search(message or "")
    return match.group(0).upper() if match else None


def extract_claim_fields(message: str, existing: dict[str, Any] | None = None) -> dict[str, Any]:
    merged: dict[str, Any] = dict(existing or {})
    text = message or ""

    policy_match = POLICY_RE.search(text)
    if policy_match:
        merged["policy_number"] = policy_match.group(0).upper()

    amount = _extract_amount(text)
    if amount is not None:
        merged["amount"] = amount

    claim_type = _extract_claim_type(text)
    if claim_type:
        merged["claim_type"] = claim_type

    description = _extract_description(text)
    if description:
        merged["description"] = description

    return merged


def missing_submit_fields(payload: dict[str, Any]) -> list[str]:
    required = ("policy_number", "claim_type", "amount", "description")
    missing: list[str] = []
    for field in required:
        value = payload.get(field)
        if value is None:
            missing.append(field)
            continue
        if isinstance(value, str) and not value.strip():
            missing.append(field)
            continue
        if field == "amount":
            try:
                if float(value) <= 0:
                    missing.append(field)
            except (TypeError, ValueError):
                missing.append(field)
    return missing


def _parse_amount(raw: str) -> float | None:
    try:
        value = float(raw.replace(",", ""))
    except ValueError:
        return None
    return value if value > 0 else None


def _extract_amount(text: str) -> float | None:
    protected_spans = [
        match.span() for match in list(POLICY_RE.finditer(text)) + list(CLAIM_ID_RE.finditer(text))
    ]
    for pattern in (CURRENCY_AMOUNT_RE, WORDS_AMOUNT_RE):
        for match in pattern.finditer(text):
            if any(start <= match.start() < end for start, end in protected_spans):
                continue
            parsed = _parse_amount(match.group(1))
            if parsed is not None:
                return parsed
    return None


def _extract_claim_type(text: str) -> str | None:
    lowered = text.lower()
    for keywords, label in CLAIM_TYPE_MAP:
        if any(keyword in lowered for keyword in keywords):
            return label
    type_match = re.search(r"claim type[:\s]+([a-z ]+)", lowered)
    if type_match:
        return type_match.group(1).strip().title()
    return None


def _extract_description(text: str) -> str | None:
    cleaned = " ".join((text or "").split())
    sentences = [part.strip() for part in re.split(r"(?<=[.!?])\s+", cleaned) if part.strip()]
    skip = ("submit", "file a claim", "file claim", "policy", "damage is", "amount")
    for sentence in sentences[1:] if len(sentences) > 1 else []:
        lowered = sentence.lower()
        if any(token in lowered for token in skip):
            continue
        if len(sentence) >= 12:
            return sentence

    if len(sentences) == 1 and len(sentences[0]) < 40:
        return None

    stripped = CLAIM_ID_RE.sub("", cleaned)
    stripped = POLICY_RE.sub("", stripped)
    stripped = re.sub(
        r"(\$\s*\d[\d,]*(?:\.\d+)?|\d[\d,]*(?:\.\d+)?\s*(?:dollars|usd))",
        "",
        stripped,
        flags=re.IGNORECASE,
    )
    stripped = re.sub(
        r"\b(i want to submit|i need to file|submit|file|a claim|claim|for policy|policy|the damage is|amount)\b",
        " ",
        stripped,
        flags=re.IGNORECASE,
    )
    stripped = " ".join(stripped.split()).strip(" .,")
    generic = {
        "",
        "a",
        "i want to",
        "water damage",
        "personal property",
    }
    if stripped.lower() in generic or len(stripped) < 12:
        return None
    return stripped
