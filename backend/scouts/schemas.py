"""Strict request/response schemas for M4 Scout Agents."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ScoutRequestDTO(BaseModel):
    query: str = Field(default="", max_length=200)
    sources: list[str] = Field(default_factory=lambda: ["hn", "github", "reddit", "yc"])
    limit_per_source: int = Field(default=15, ge=1, le=100)


class RawScoutItem(BaseModel):
    external_id: str
    platform: str
    title: str
    summary: str
    url: str
    published_at: str | None = None
    fetched_at: str
    raw_text: str
    niche_hints: list[str] = Field(default_factory=list)
    stage: str = "unknown"
    funding_usd: float | None = None
