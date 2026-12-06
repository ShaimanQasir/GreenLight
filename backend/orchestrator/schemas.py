"""Strict request DTOs for M3 Orchestrator endpoints."""

from __future__ import annotations

from pydantic import BaseModel, Field

from backend.shared.schemas import DimensionName, StudentProfile


class StartValidateDTO(BaseModel):
    user_id: str
    profile_version_id: str
    profile: StudentProfile
    title: str = Field(min_length=3, max_length=200)
    pitch_text: str = Field(min_length=10, max_length=4000)
    target_user: str = ""
    problem_statement: str = ""
    estimated_hours: float | None = Field(default=None, gt=0, le=5000)
    skip_clarification: bool = False
    simulate_expensive_scout: bool = False


class StartDiscoverDTO(BaseModel):
    user_id: str
    profile_version_id: str
    profile: StudentProfile
    niche_wish: str = ""
    max_candidates: int = Field(default=3, ge=1, le=8)


class SubmitAnswerDTO(BaseModel):
    user_id: str
    answers: dict[str, str] = Field(min_length=1)


class SubmitApprovalDTO(BaseModel):
    user_id: str
    approved: bool
    note: str = ""


class TriggerChallengeDTO(BaseModel):
    user_id: str
    claim_id: str | None = None
    dimension: DimensionName
    claim_text: str = Field(min_length=5)
    counter_hint: str = ""


class TriggerWhatIfDTO(BaseModel):
    user_id: str
    target_dimension: DimensionName
    proposed_change: str = Field(min_length=3)
    new_pitch_text: str | None = None
