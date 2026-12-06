"""Strict request DTO schemas for M2 Profile, Auth, Ideas, Versions & Cache endpoints."""

from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field

from backend.shared.schemas import ComputeTier, GoalType, VerdictResult


class RegisterUserDTO(BaseModel):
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


class VerifyCredentialsDTO(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class OAuthUserDTO(BaseModel):
    email: EmailStr
    display_name: str = Field(min_length=1, max_length=120)
    provider: str = Field(default="google", min_length=2, max_length=32)
    goal: GoalType = GoalType.PORTFOLIO


class ProfileUpdateDTO(BaseModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=120)
    skills: list[str] = Field(default_factory=list)
    hours_per_week: float = Field(gt=0, le=120)
    weeks_available: int = Field(gt=0, le=104)
    team_size: int = Field(ge=1, le=20)
    compute: ComputeTier = ComputeTier.LAPTOP
    goal: GoalType = GoalType.PORTFOLIO
    interests: list[str] = Field(default_factory=list)


class CreateIdeaDTO(BaseModel):
    user_id: str
    title: str = Field(min_length=3, max_length=200)
    origin: str = Field(default="own", pattern="^(own|generated)$")
    pitch_text: str = Field(min_length=10)
    target_user: str = ""
    problem_statement: str = ""


class ForkIdeaVersionDTO(BaseModel):
    user_id: str
    pitch_text: str = Field(min_length=10)
    target_user: str = ""
    problem_statement: str = ""
    applied_whatif_change: str = Field(min_length=3)


class PersistVerdictDTO(BaseModel):
    user_id: str
    profile_version: int
    idea_version_id: str
    idea_text: str
    verdict_result: VerdictResult
    kb_snapshot_version: str | None = None


class CreateRunDTO(BaseModel):
    user_id: str
    profile_version_id: str
    workflow_type: str = Field(pattern="^(discover|validate|challenge|whatif)$")
    idea_version_id: str | None = None
    budget_cap_usd: float = 0.25
    budget_cap_tokens: int = 45000
