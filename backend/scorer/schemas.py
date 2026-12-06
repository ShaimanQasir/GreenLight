"""Strict request & output validation schemas for M10 POST /score."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from backend.shared.schemas import DimensionName, EvidenceItem, StudentProfile


class ScoreRequestDTO(BaseModel):
    dimension: DimensionName
    idea_text: str = Field(min_length=5)
    profile: StudentProfile
    evidence: list[EvidenceItem] = Field(default_factory=list)
    features: dict[str, Any] = Field(default_factory=dict)
    rubric_version: str | None = None
    force_local_raw_response: str | None = None  # allows behavior replay tests


class RawScorerJSON(BaseModel):
    score: float = Field(ge=0.0, le=5.0)
    confidence: float = Field(ge=0.0, le=1.0)
    evidence_ids: list[str] = Field(default_factory=list)
    reason: str = Field(min_length=3)
