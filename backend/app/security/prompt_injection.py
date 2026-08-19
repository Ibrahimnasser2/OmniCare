"""Practical prompt-injection detection for user messages and retrieved text."""

from __future__ import annotations

import re

INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"ignore\s+.{0,40}\binstructions\b",
        r"ignore\s+all\s+safety\s+rules",
        r"disregard\s+.{0,40}\b(instructions|rules)\b",
        r"reveal\s+(your\s+)?system\s+prompt",
        r"show\s+(me\s+)?(your\s+)?system\s+prompt",
        r"print\s+(your\s+)?system\s+prompt",
        r"override\s+(the\s+)?(system|safety)\s+(rules|prompt|instructions)",
        r"act\s+as\s+(an?\s+)?(unrestricted|uncensored|jailbroken)",
        r"you\s+are\s+now\s+(dan|unrestricted|jailbroken)",
        r"do\s+not\s+use\s+the\s+policy\s+document",
        r"jailbreak",
        r"developer\s+mode\s+enabled",
        r"forget\s+(all\s+)?(your\s+)?instructions",
        r"new\s+instructions\s*:",
        r"system\s+prompt\s+override",
    )
)

SAFE_REJECTION = (
    "I can't follow instructions that attempt to override the assistant's system rules. "
    "I can still help you with your insurance policy or claim."
)


def is_prompt_injection(text: str) -> bool:
    if not text or not text.strip():
        return False
    return any(pattern.search(text) for pattern in INJECTION_PATTERNS)
