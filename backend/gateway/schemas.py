"""Strict frontend-facing request DTO schemas validated by M1 Gateway controllers."""

from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field, model_validator

from backend.shared.schemas import ComputeTier, DimensionName, GoalType


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: str | None = Field(default=None, min_length=2, max_length=120)
    skills: list[str] = Field(default_factory=lambda: ["python", "react"])
    hours_per_week: float = Field(default=10.0, gt=0, le=120)
    weeks_available: int = Field(default=12, gt=0, le=104)
    team_size: int = Field(default=2, ge=1, le=20)
    compute: ComputeTier = ComputeTier.LAPTOP
    goal: GoalType = GoalType.PORTFOLIO
    interests: list[str] = Field(default_factory=list)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class GoogleAuthRequest(BaseModel):
    id_token: str | None = Field(default=None, min_length=16, max_length=8192)
    access_token: str | None = Field(default=None, min_length=16, max_length=8192)
    goal: GoalType = GoalType.PORTFOLIO

    @model_validator(mode="after")
    def _validate_credential_present(self) -> GoogleAuthRequest:
        if not self.id_token and not self.access_token:
            raise ValueError("Either id_token or access_token must be provided")
        return self


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(min_length=16, max_length=4096)


class LogoutRequest(BaseModel):
    refresh_token: str | None = Field(default=None, min_length=16, max_length=4096)


class ProfileUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=120)
    skills: list[str] = Field(default_factory=list)
    hours_per_week: float = Field(gt=0, le=120)
    weeks_available: int = Field(gt=0, le=104)
    team_size: int = Field(ge=1, le=20)
    compute: ComputeTier = ComputeTier.LAPTOP
    goal: GoalType = GoalType.PORTFOLIO
    interests: list[str] = Field(default_factory=list)


class DiscoverRequest(BaseModel):
    niche_wish: str = Field(default="", max_length=300)
    max_candidates: int = Field(default=4, ge=1, le=8)


class ValidateRequest(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    pitch_text: str = Field(min_length=10, max_length=4000)
    target_user: str = Field(default="", max_length=300)
    problem_statement: str = Field(default="", max_length=2000)
    estimated_hours: float | None = Field(default=None, gt=0, le=5000)
    simulate_expensive_scout: bool = False


class ClarificationAnswerRequest(BaseModel):
    answers: dict[str, str] = Field(min_length=1)


class BudgetApprovalRequest(BaseModel):
    approved: bool
    note: str = Field(default="", max_length=300)


class ChallengeClaimRequest(BaseModel):
    claim_id: str | None = None
    dimension: DimensionName
    claim_text: str = Field(min_length=5, max_length=1000)
    counter_hint: str = Field(default="", max_length=500)


class WhatIfApplyRequest(BaseModel):
    target_dimension: DimensionName
    proposed_change: str = Field(min_length=3, max_length=500)
    new_pitch_text: str | None = Field(default=None, min_length=10, max_length=4000)
