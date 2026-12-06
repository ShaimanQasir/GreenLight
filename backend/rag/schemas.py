"""Strict request/response DTOs for M6 RAG search, M6i ingestion, and RAGOps endpoints."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from backend.scouts.schemas import RawScoutItem


class IngestBatchRequestDTO(BaseModel):
    source_platform: str = "mixed"
    items: list[RawScoutItem] = Field(min_length=1)


class SearchKBRequestDTO(BaseModel):
    query: str = Field(min_length=2, max_length=500)
    top_k: int = Field(default=6, ge=1, le=50)
    source: str | None = None
    niche: str | None = None
    date_from: str | None = None
    date_to: str | None = None
    bypass_cache: bool = False
    diversify_cards: bool = True


class ChunkFetchRequestDTO(BaseModel):
    evidence_ids: list[str] = Field(min_length=1, max_length=50)


class RAGOpsEvalRequestDTO(BaseModel):
    top_k: int = Field(default=5, ge=1, le=20)
    dataset_path: str | None = None


class RAGOpsClaimAuditItem(BaseModel):
    claim_id: str = Field(min_length=1, max_length=80)
    claim_text: str = Field(min_length=3, max_length=2000)
    evidence_ids: list[str] = Field(default_factory=list)


class RAGOpsGroundingRequestDTO(BaseModel):
    claims: list[RAGOpsClaimAuditItem] = Field(min_length=1, max_length=50)
    extra_metadata: dict[str, Any] = Field(default_factory=dict)
