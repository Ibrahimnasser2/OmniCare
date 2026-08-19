"""Pydantic contracts for the API, tools, and RAG documents."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    user_id: str = Field(..., min_length=1, max_length=128)
    message: str = Field(..., min_length=1, max_length=8000)


class ToolCallRecord(BaseModel):
    tool: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class ChatResponse(BaseModel):
    response: str
    sources: list[str] = Field(default_factory=list)
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str = "healthy"


class SubmitClaimInput(BaseModel):
    policy_number: str = Field(..., min_length=1)
    claim_type: str = Field(..., min_length=1)
    amount: float = Field(..., gt=0)
    description: str = Field(..., min_length=1)

    @field_validator("policy_number", "claim_type", "description")
    @classmethod
    def strip_nonempty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty or whitespace")
        return cleaned

    @field_validator("amount")
    @classmethod
    def amount_must_be_finite(cls, value: float) -> float:
        if value != value or value in (float("inf"), float("-inf")):
            raise ValueError("Amount must be a finite number")
        return round(float(value), 2)


class ClaimRecord(BaseModel):
    claim_id: str
    policy_number: str
    claim_type: str
    status: str
    amount: float
    description: str | None = None


class ClaimLookupResult(BaseModel):
    found: bool
    claim: ClaimRecord | None = None
    message: str


class SubmitClaimResult(BaseModel):
    claim_id: str
    status: str
    message: str


class PolicyChunk(BaseModel):
    section: str
    content: str
    source: str
    score: float | None = None
