"""Complete 3NF SQLAlchemy 2.0 ORM models for Greenlight (App + KB + AgenticOps)."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import UserDefinedType

from backend.shared.database import Base

JSONVariant = JSON().with_variant(postgresql.JSONB(astext_type=Text()), "postgresql")


class _PgVectorCol(UserDefinedType[list[float]]):
    """Stores 384-d vectors natively as pgvector VECTOR(384) in PostgreSQL."""

    cache_ok = True

    def __init__(self, dims: int = 384) -> None:
        self.dims = dims

    def get_col_spec(self, **_kw: Any) -> str:
        return f"VECTOR({self.dims})"

    def bind_processor(self, _dialect: Any) -> Any:
        def process(value: list[float] | str | None) -> str | None:
            if value is None:
                return None
            if isinstance(value, str):
                return value
            return "[" + ",".join(str(float(x)) for x in value) + "]"

        return process

    def result_processor(self, _dialect: Any, _coltype: Any) -> Any:
        def process(value: Any) -> list[float] | None:
            if value is None:
                return None
            if isinstance(value, list):
                return [float(x) for x in value]
            if isinstance(value, str):
                trimmed = value.strip().strip("[]")
                return [float(x) for x in trimmed.split(",")] if trimmed else []
            return [float(x) for x in value]

        return process


PgVectorVariant = JSON().with_variant(_PgVectorCol(384), "postgresql")


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(UTC)


# ---------------------------------------------------------------------------
# A. Application & User Profile Domain (3NF)
# ---------------------------------------------------------------------------


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class GoalWeightPreset(Base):
    __tablename__ = "goal_weight_presets"
    __table_args__ = (UniqueConstraint("goal_code", "version", name="uq_goal_version"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    goal_code: Mapped[str] = mapped_column(String(32), nullable=False)
    version: Mapped[str] = mapped_column(String(16), nullable=False)
    w_demand: Mapped[float] = mapped_column(Float, nullable=False)
    w_competition: Mapped[float] = mapped_column(Float, nullable=False)
    w_differentiation: Mapped[float] = mapped_column(Float, nullable=False)
    w_feasibility: Mapped[float] = mapped_column(Float, nullable=False)
    w_risk: Mapped[float] = mapped_column(Float, nullable=False)
    w_learning: Mapped[float] = mapped_column(Float, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ProfileVersion(Base):
    __tablename__ = "profile_versions"
    __table_args__ = (UniqueConstraint("user_id", "version_num", name="uq_user_profile_version"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_num: Mapped[int] = mapped_column(Integer, nullable=False)
    hours_per_week: Mapped[float] = mapped_column(Float, nullable=False)
    weeks_available: Mapped[int] = mapped_column(Integer, nullable=False)
    team_size: Mapped[int] = mapped_column(Integer, nullable=False)
    compute_tier: Mapped[str] = mapped_column(String(24), nullable=False)
    goal_preset_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("goal_weight_presets.id"), nullable=False
    )
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class SkillCatalog(Base):
    __tablename__ = "skills_catalog"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    category: Mapped[str] = mapped_column(String(48), default="general", nullable=False)


class ProfileSkill(Base):
    __tablename__ = "profile_skills"

    profile_version_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("profile_versions.id", ondelete="CASCADE"), primary_key=True
    )
    skill_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("skills_catalog.id", ondelete="CASCADE"), primary_key=True
    )
    proficiency: Mapped[int] = mapped_column(Integer, default=3, nullable=False)


class ProfileInterest(Base):
    __tablename__ = "profile_interests"

    profile_version_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("profile_versions.id", ondelete="CASCADE"), primary_key=True
    )
    interest_tag: Mapped[str] = mapped_column(String(64), primary_key=True)


# ---------------------------------------------------------------------------
# B. Knowledge Base & Niche Analytics Domain (M6, M6i, M7 — 3NF)
# ---------------------------------------------------------------------------


class IngestionRun(Base):
    __tablename__ = "ingestion_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    source_platform: Mapped[str] = mapped_column(String(48), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    fetched_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    added_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    deduped_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    blocked_injection_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Niche(Base):
    __tablename__ = "niches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    size: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    trend_slope: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    lifecycle_stage: Mapped[str] = mapped_column(String(24), default="flat", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class NicheStat(Base):
    __tablename__ = "niche_stats"

    niche_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("niches.id", ondelete="CASCADE"), primary_key=True
    )
    month: Mapped[date] = mapped_column(Date, primary_key=True)
    launches: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    mentions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    complaint_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    avg_sentiment: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    momentum_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)


class Card(Base):
    __tablename__ = "cards"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    canonical_name: Mapped[str] = mapped_column(String(200), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    problem: Mapped[str] = mapped_column(Text, default="", nullable=False)
    customer: Mapped[str] = mapped_column(Text, default="", nullable=False)
    stage: Mapped[str] = mapped_column(String(32), default="unknown", nullable=False)
    funding_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    cleaned_text: Mapped[str] = mapped_column(Text, nullable=False)
    dedupe_fingerprint: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class CardNiche(Base):
    __tablename__ = "card_niches"

    card_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("cards.id", ondelete="CASCADE"), primary_key=True
    )
    niche_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("niches.id", ondelete="CASCADE"), primary_key=True
    )
    similarity_score: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class CardSource(Base):
    __tablename__ = "card_sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    card_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("cards.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ingestion_run_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("ingestion_runs.id", ondelete="SET NULL"), nullable=True
    )
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    external_id: Mapped[str] = mapped_column(String(120), nullable=False)
    url: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class CardChunk(Base):
    __tablename__ = "card_chunks"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)  # e.g., card_8f21#c2
    card_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("cards.id", ondelete="CASCADE"), nullable=False, index=True
    )
    card_source_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("card_sources.id", ondelete="SET NULL"), nullable=True
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(PgVectorVariant, nullable=False, default=list)
    embedding_model: Mapped[str] = mapped_column(String(80), default="bge-small-en-v1.5")
    sanitized_clean: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class NicheGap(Base):
    __tablename__ = "niche_gaps"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    niche_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("niches.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    problem_summary: Mapped[str] = mapped_column(Text, nullable=False)
    missing_feature_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    severity_score: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    discovered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class NicheGapEvidence(Base):
    __tablename__ = "niche_gap_evidences"

    gap_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("niche_gaps.id", ondelete="CASCADE"), primary_key=True
    )
    chunk_id: Mapped[str] = mapped_column(
        String(48), ForeignKey("card_chunks.id", ondelete="CASCADE"), primary_key=True
    )


# ---------------------------------------------------------------------------
# C. Ideas, Workflow Runs, Verdicts & Challenges Domain (M2, M3, M11, M12)
# ---------------------------------------------------------------------------


class Idea(Base):
    __tablename__ = "ideas"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    origin: Mapped[str] = mapped_column(String(24), default="own", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class IdeaVersion(Base):
    __tablename__ = "idea_versions"
    __table_args__ = (UniqueConstraint("idea_id", "version_num", name="uq_idea_version_num"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    idea_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ideas.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_num: Mapped[int] = mapped_column(Integer, nullable=False)
    parent_version_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("idea_versions.id", ondelete="SET NULL"), nullable=True
    )
    primary_niche_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("niches.id", ondelete="SET NULL"), nullable=True
    )
    title_snapshot: Mapped[str] = mapped_column(String(200), nullable=False)
    pitch_text: Mapped[str] = mapped_column(Text, nullable=False)
    target_user: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    problem_statement: Mapped[str] = mapped_column(Text, default="", nullable=False)
    applied_whatif_change: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class WorkflowRun(Base):
    __tablename__ = "workflow_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    profile_version_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("profile_versions.id"), nullable=False
    )
    idea_version_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("idea_versions.id", ondelete="SET NULL"), nullable=True
    )
    parent_run_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("workflow_runs.id", ondelete="SET NULL"), nullable=True
    )
    workflow_type: Mapped[str] = mapped_column(String(24), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="queued", nullable=False)
    current_step: Mapped[str] = mapped_column(String(64), default="intake", nullable=False)
    budget_cap_usd: Mapped[float] = mapped_column(Float, default=0.25, nullable=False)
    budget_cap_tokens: Mapped[int] = mapped_column(Integer, default=45000, nullable=False)
    cache_hit: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RunClarification(Base):
    __tablename__ = "run_clarifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workflow_runs.id", ondelete="CASCADE"), nullable=False
    )
    question_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    target_dimension: Mapped[str] = mapped_column(String(32), nullable=False)
    impact_rationale: Mapped[str] = mapped_column(Text, default="", nullable=False)
    answer_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False)
    asked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Approval(Base):
    __tablename__ = "approvals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workflow_runs.id", ondelete="CASCADE"), nullable=False
    )
    action_type: Mapped[str] = mapped_column(String(48), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, nullable=False)
    current_spend_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    decision: Mapped[str] = mapped_column(String(24), default="pending", nullable=False)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Rubric(Base):
    __tablename__ = "rubrics"
    __table_args__ = (UniqueConstraint("dimension_code", "version", name="uq_rubric_dim_ver"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    dimension_code: Mapped[str] = mapped_column(String(32), nullable=False)
    version: Mapped[str] = mapped_column(String(48), nullable=False)
    scale_min: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    scale_max: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    anchors_json: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict)
    yaml_sha256: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Verdict(Base):
    __tablename__ = "verdicts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    idea_version_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("idea_versions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    workflow_run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workflow_runs.id", ondelete="CASCADE"), nullable=False
    )
    verdict: Mapped[str] = mapped_column(String(32), nullable=False)
    stability: Mapped[str] = mapped_column(String(24), nullable=False)
    weighted_score: Mapped[float] = mapped_column(Float, nullable=False)
    overall_confidence: Mapped[float] = mapped_column(Float, nullable=False)
    weakest_dimension: Mapped[str | None] = mapped_column(String(32), nullable=True)
    insufficiency_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    engine_version: Mapped[str] = mapped_column(String(32), nullable=False)
    rubric_bundle_version: Mapped[str] = mapped_column(String(32), nullable=False)
    t_go: Mapped[float] = mapped_column(Float, default=70.0, nullable=False)
    t_no: Mapped[float] = mapped_column(Float, default=50.0, nullable=False)
    floor_threshold: Mapped[float] = mapped_column(Float, default=1.5, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class VerdictGateResult(Base):
    __tablename__ = "verdict_gate_results"

    verdict_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("verdicts.id", ondelete="CASCADE"), primary_key=True
    )
    gate_name: Mapped[str] = mapped_column(String(32), primary_key=True)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    failure_verdict: Mapped[str | None] = mapped_column(String(32), nullable=True)
    detail_reason: Mapped[str] = mapped_column(Text, nullable=False)
    blocking_card_id: Mapped[str | None] = mapped_column(
        String(32), ForeignKey("cards.id", ondelete="SET NULL"), nullable=True
    )


class DimensionScoreRow(Base):
    __tablename__ = "dimension_scores"
    __table_args__ = (UniqueConstraint("verdict_id", "dimension_code", name="uq_verdict_dim"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    verdict_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("verdicts.id", ondelete="CASCADE"), nullable=False
    )
    dimension_code: Mapped[str] = mapped_column(String(32), nullable=False)
    rubric_id: Mapped[str] = mapped_column(String(36), ForeignKey("rubrics.id"), nullable=False)
    model_tag: Mapped[str] = mapped_column(String(64), nullable=False)
    raw_score: Mapped[float] = mapped_column(Float, nullable=False)
    challenge_penalty: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    final_score: Mapped[float] = mapped_column(Float, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    computed_features_json: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict)
    abstained: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class DimensionScoreEvidence(Base):
    __tablename__ = "dimension_score_evidences"

    dimension_score_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("dimension_scores.id", ondelete="CASCADE"), primary_key=True
    )
    chunk_id: Mapped[str] = mapped_column(
        String(48), ForeignKey("card_chunks.id", ondelete="CASCADE"), primary_key=True
    )
    relevance_rank: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    quote_excerpt: Mapped[str] = mapped_column(Text, default="", nullable=False)


class VerdictSensitivityRun(Base):
    __tablename__ = "verdict_sensitivity_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    verdict_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("verdicts.id", ondelete="CASCADE"), nullable=False
    )
    perturbation_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    target_dimension: Mapped[str] = mapped_column(String(32), nullable=False)
    perturbed_score: Mapped[float] = mapped_column(Float, nullable=False)
    perturbed_verdict: Mapped[str] = mapped_column(String(32), nullable=False)
    flipped: Mapped[bool] = mapped_column(Boolean, nullable=False)


class VerdictWhatIfProposal(Base):
    __tablename__ = "verdict_whatif_proposals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    verdict_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("verdicts.id", ondelete="CASCADE"), nullable=False
    )
    rank: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    proposed_change: Mapped[str] = mapped_column(Text, nullable=False)
    target_dimension: Mapped[str] = mapped_column(String(32), nullable=False)
    required_score: Mapped[float] = mapped_column(Float, nullable=False)
    projected_score: Mapped[float] = mapped_column(Float, nullable=False)
    projected_verdict: Mapped[str] = mapped_column(String(32), nullable=False)
    projected_stability: Mapped[str] = mapped_column(String(24), nullable=False)


class VerdictClaim(Base):
    __tablename__ = "verdict_claims"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    verdict_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("verdicts.id", ondelete="CASCADE"), nullable=False
    )
    dimension_code: Mapped[str] = mapped_column(String(32), nullable=False)
    claim_text: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="supported", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ClaimEvidence(Base):
    __tablename__ = "claim_evidences"

    claim_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("verdict_claims.id", ondelete="CASCADE"), primary_key=True
    )
    chunk_id: Mapped[str] = mapped_column(
        String(48), ForeignKey("card_chunks.id", ondelete="CASCADE"), primary_key=True
    )


class ClaimChallenge(Base):
    __tablename__ = "claim_challenges"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    claim_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("verdict_claims.id", ondelete="CASCADE"), nullable=False
    )
    workflow_run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workflow_runs.id", ondelete="CASCADE"), nullable=False
    )
    skeptic_argument: Mapped[str] = mapped_column(Text, nullable=False)
    critic_decision: Mapped[str] = mapped_column(String(24), nullable=False)
    score_delta: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    confidence_delta: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    critic_rationale: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    idea_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ideas.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ConversationTurn(Base):
    __tablename__ = "conversation_turns"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    conversation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False
    )
    turn_index: Mapped[int] = mapped_column(Integer, nullable=False)
    role: Mapped[str] = mapped_column(String(24), nullable=False)
    message_type: Mapped[str] = mapped_column(String(32), default="chat", nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# ---------------------------------------------------------------------------
# D. AgenticOps Domain (M13 — 3NF)
# ---------------------------------------------------------------------------


class TraceIndex(Base):
    __tablename__ = "traces_index"

    run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workflow_runs.id", ondelete="CASCADE"), primary_key=True
    )
    total_tokens_in: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_tokens_out: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_latency_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    cache_hits: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    fallbacks_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    blocked_injections: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="running", nullable=False)
    jsonl_path: Mapped[str] = mapped_column(String(255), default="", nullable=False)


class TraceStep(Base):
    __tablename__ = "trace_steps"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workflow_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    step_id: Mapped[int] = mapped_column(Integer, nullable=False)
    parent_step_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    agent_name: Mapped[str] = mapped_column(String(64), nullable=False)
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    tool_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    input_json: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict)
    output_json: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict)
    tokens_in: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    retries: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    model_tag: Mapped[str | None] = mapped_column(String(64), nullable=True)
    cache_hit: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    error_msg: Mapped[str | None] = mapped_column(Text, nullable=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class EvalRun(Base):
    __tablename__ = "eval_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    dataset_name: Mapped[str] = mapped_column(String(120), nullable=False)
    model_tag: Mapped[str] = mapped_column(String(64), nullable=False)
    rubric_bundle_version: Mapped[str] = mapped_column(String(32), nullable=False)
    verdict_accuracy: Mapped[float] = mapped_column(Float, nullable=False)
    false_go_on_nogo_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    confusion_matrix_json: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict)
    retrieval_recall_at_5: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    injection_block_rate: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    passed_baseline: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class DriftReport(Base):
    __tablename__ = "drift_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    ingestion_run_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("ingestion_runs.id", ondelete="SET NULL"), nullable=True
    )
    median_freshness_days: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    niche_coverage_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    verdict_distribution_json: Mapped[dict[str, Any]] = mapped_column(JSONVariant, default=dict)
    kl_divergence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    drift_alert: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
