"""Strict DTO schemas for M7 Niche & Trend Analyst."""

from __future__ import annotations

from pydantic import BaseModel, Field

from backend.shared.schemas import EvidenceItem


class ComputeFeaturesRequestDTO(BaseModel):
    idea_text: str = Field(min_length=3)
    target_user: str = ""
    evidence: list[EvidenceItem] = Field(default_factory=list)
    niche_slug: str | None = None
