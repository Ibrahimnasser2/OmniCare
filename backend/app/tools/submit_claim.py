"""Tool: submit a new insurance claim with Pydantic validation."""

from __future__ import annotations

import logging
from typing import Any

from pydantic import ValidationError

from app.models.schemas import SubmitClaimInput, SubmitClaimResult
from app.tools.claims_store import ClaimsStoreError, append_claim, next_claim_id

logger = logging.getLogger(__name__)


def submit_claim(
    policy_number: str,
    claim_type: str,
    amount: Any,
    description: str,
) -> SubmitClaimResult:
    """Validate inputs, append a claim to mock_claims.json, and return a confirmation ID."""
    try:
        payload = SubmitClaimInput(
            policy_number=policy_number,
            claim_type=claim_type,
            amount=amount,
            description=description,
        )
    except ValidationError as exc:
        raise ValueError(_first_validation_message(exc)) from exc

    record = {
        "claim_id": next_claim_id(),
        "policy_number": payload.policy_number,
        "claim_type": payload.claim_type,
        "status": "Submitted",
        "amount": payload.amount,
        "description": payload.description,
    }

    try:
        saved = append_claim(record)
    except ClaimsStoreError as exc:
        logger.exception("Failed to persist new claim")
        raise RuntimeError("Unable to save the claim at this time. Please try again.") from exc

    return SubmitClaimResult(
        claim_id=saved["claim_id"],
        status="Submitted",
        message="Claim submitted successfully.",
    )


def _first_validation_message(exc: ValidationError) -> str:
    errors = exc.errors()
    if not errors:
        return "Invalid claim submission."
    first = errors[0]
    field = ".".join(str(part) for part in first.get("loc", ())) or "input"
    message = first.get("msg", "invalid value")
    return f"Invalid {field}: {message}"
