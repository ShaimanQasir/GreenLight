"""Strict DTOs for M8 Ideation Debate and Claim Challenge endpoints."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from backend.shared.schemas import DimensionName, EvidenceItem, StudentProfile


class IdeateDebateRequestDTO(BaseModel):
    profile: StudentProfile
    niche_wish: str = ""
    niches: list[dict[str, Any]] = Field(default_factory=list)
    evidence_pool: list[EvidenceItem] = Field(default_factory=list)
    max_rounds: int = Field(default=3, ge=1, le=3)
    max_candidates: int = Field(default=4, ge=1, le=8)


class ChallengeObjectionRequestDTO(BaseModel):
    claim_id: str
    dimension: DimensionName
    claim_text: str = Field(min_length=5)
    counter_hint: str = ""
    evidence_pool: list[EvidenceItem] = Field(default_factory=list)
