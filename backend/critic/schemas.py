"""Strict DTOs for M12 Critic & Guardrails."""

from __future__ import annotations

from pydantic import BaseModel, Field

from backend.shared.schemas import ClaimCheckItem, EvidenceItem


class InputGuardRequestDTO(BaseModel):
    text: str = Field(min_length=1, max_length=6000)


class ClaimCheckRequestDTO(BaseModel):
    claims: list[ClaimCheckItem] = Field(min_length=1)
    evidence_pool: list[EvidenceItem] = Field(default_factory=list)


class BudgetCheckRequestDTO(BaseModel):
    current_cost_usd: float = Field(ge=0.0)
    projected_additional_usd: float = Field(ge=0.0)
    tokens_used: int = Field(ge=0)
    pages_fetched: int = Field(ge=0)
