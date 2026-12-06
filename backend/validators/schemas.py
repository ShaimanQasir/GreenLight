"""Strict DTOs for M9 Validation Scorers."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from backend.shared.schemas import EvidenceItem, StudentProfile


class ValidateScoresRequestDTO(BaseModel):
    idea_text: str = Field(min_length=5)
    profile: StudentProfile
    evidence: list[EvidenceItem] = Field(default_factory=list)
    features: dict[str, Any] = Field(default_factory=dict)
