import pytest
from pydantic import ValidationError

from app.models.schemas import SubmitClaimInput
from app.tools.claim_status import get_claim_status
from app.tools.submit_claim import submit_claim


def test_get_claim_status_approved(data_dir):
    result = get_claim_status("CLM-8821")
    assert result.found is True
    assert result.claim is not None
    assert result.claim.status == "Approved"
    assert result.claim.policy_number == "POL-1092"


def test_get_claim_status_unknown(data_dir):
    result = get_claim_status("CLM-9999")
    assert result.found is False
    assert result.claim is None
    assert "not found" in result.message.lower() or "no claim" in result.message.lower()


def test_get_claim_status_missing_id(data_dir):
    result = get_claim_status("  ")
    assert result.found is False
    assert "required" in result.message.lower()


def test_submit_claim_valid(data_dir):
    result = submit_claim(
        policy_number="POL-1092",
        claim_type="Water Damage",
        amount=3500,
        description="A pipe burst and damaged the kitchen.",
    )
    assert result.claim_id.startswith("CLM-")
    assert result.status == "Submitted"
    assert "success" in result.message.lower()
    stored = (data_dir / "mock_claims.json").read_text(encoding="utf-8")
    assert result.claim_id in stored


def test_submit_claim_invalid_amount(data_dir):
    with pytest.raises(ValueError, match="amount"):
        submit_claim(
            policy_number="POL-1092",
            claim_type="Water Damage",
            amount=-10,
            description="Broken pipe",
        )


def test_submit_claim_zero_amount(data_dir):
    with pytest.raises(ValueError, match="amount"):
        submit_claim(
            policy_number="POL-1092",
            claim_type="Water Damage",
            amount=0,
            description="Broken pipe",
        )


def test_submit_claim_missing_description(data_dir):
    with pytest.raises(ValueError):
        submit_claim(
            policy_number="POL-1092",
            claim_type="Water Damage",
            amount=100,
            description="   ",
        )


def test_submit_claim_missing_required_fields():
    with pytest.raises(ValidationError):
        SubmitClaimInput(
            policy_number="POL-1092",
            claim_type="Water Damage",
            amount=100,
        )
