"""Strict request DTOs for M11 Deterministic Verdict Engine endpoints."""

from __future__ import annotations

from pydantic import BaseModel, Field

from backend.shared.schemas import (
    DimensionName,
    DimensionScore,
    StudentProfile,
)


class EvidenceGateMeta(BaseModel):
    """Quantitative metadata computed by M6/M7/M12 required for deterministic hard gates."""

    n_sources: int = Field(ge=0)
    n_platforms: int = Field(ge=0)
    estimated_hours: float = Field(ge=0.0)
    legal_or_safety_blocker: bool = False
    blocker_name: str | None = None
    same_user_clone: bool = False
    duplicate_card_id: str | None = None


class VerdictRequest(BaseModel):
    """Input payload validated by M11 POST /verdict controller."""

    idea_id: str
    version: int = Field(default=1, ge=1)
    run_id: str
    profile: StudentProfile
    scores: list[DimensionScore] = Field(min_length=6, max_length=6)
    evidence_meta: EvidenceGateMeta
    accepted_challenges: dict[DimensionName, int] = Field(default_factory=dict)


class WhatIfRequest(BaseModel):
    """Input payload validated by M11 POST /whatif controller."""

    verdict_input: VerdictRequest
    apply_target_dimension: DimensionName | None = None
    apply_new_score: float | None = Field(default=None, ge=0.0, le=5.0)
