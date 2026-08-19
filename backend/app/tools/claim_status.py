"""Tool: look up an insurance claim by ID."""

from __future__ import annotations

import logging

from app.models.schemas import ClaimLookupResult, ClaimRecord
from app.tools.claims_store import ClaimsStoreError, find_claim

logger = logging.getLogger(__name__)


def get_claim_status(claim_id: str) -> ClaimLookupResult:
    """Return claim details from mock_claims.json, or a not-found result."""
    cleaned = (claim_id or "").strip()
    if not cleaned:
        return ClaimLookupResult(
            found=False,
            claim=None,
            message="A claim ID is required. Please provide a value such as CLM-8821.",
        )

    try:
        record = find_claim(cleaned)
    except ClaimsStoreError as exc:
        logger.exception("Failed to read claims store")
        return ClaimLookupResult(found=False, claim=None, message=str(exc))

    if record is None:
        return ClaimLookupResult(
            found=False,
            claim=None,
            message=f"No claim was found with ID {cleaned.upper()}.",
        )

    claim = ClaimRecord(
        claim_id=str(record.get("claim_id")),
        policy_number=str(record.get("policy_number")),
        claim_type=str(record.get("claim_type")),
        status=str(record.get("status")),
        amount=float(record.get("amount", 0)),
        description=record.get("description"),
    )
    return ClaimLookupResult(
        found=True,
        claim=claim,
        message=f"Claim {claim.claim_id} is currently {claim.status}.",
    )
