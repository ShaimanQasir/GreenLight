"""Transactional business services for M2 Profile, Ideas, Versions, Verdicts & Cache."""

from __future__ import annotations

import secrets
from typing import Any

from pwdlib import PasswordHash

from backend.profile.models import (
    DimensionScoreRow,
    Verdict,
    VerdictGateResult,
    VerdictSensitivityRun,
    VerdictWhatIfProposal,
)
from backend.profile.repositories import IdeaVerdictRepository, UserProfileRepository
from backend.profile.schemas import (
    CreateIdeaDTO,
    ForkIdeaVersionDTO,
    OAuthUserDTO,
    PersistVerdictDTO,
    ProfileUpdateDTO,
    RegisterUserDTO,
    VerifyCredentialsDTO,
)
from backend.shared.database import DatabaseManager
from backend.shared.redis_client import VersionedCache, build_verdict_cache_key
from backend.shared.responses import ConflictError, NotFoundError, UnauthorizedError
from backend.shared.schemas import ComputeTier, GoalType, StudentProfile

_PWD_HASHER = PasswordHash.recommended()


class ProfileService:
    """Handles user auth, profile creation/versioning, and atomic transactions."""

    def __init__(
        self,
        db: DatabaseManager,
        cache: VersionedCache | None = None,
        repo: UserProfileRepository | None = None,
    ) -> None:
        self._db = db
        self._cache = cache
        self._repo = repo or UserProfileRepository()

    async def register_user(self, dto: RegisterUserDTO) -> dict[str, Any]:
        """Atomically create user + v1 profile + normalized skills + interests."""
        async with self._db.transaction() as sess:
            existing = await self._repo.get_user_by_email(sess, dto.email)
            if existing is not None:
                raise ConflictError("Email is already registered")

            pw_hash = _PWD_HASHER.hash(dto.password)
            raw_prefix = dto.email.split("@", 1)[0]
            local_part = raw_prefix.replace(".", " ").replace("_", " ").replace("-", " ").strip()
            fallback_name = local_part.title()[:120] if len(local_part) >= 2 else "Product Builder"
            resolved_name = (dto.display_name or "").strip()[:120] or fallback_name
            user = await self._repo.create_user(
                sess,
                email=dto.email,
                password_hash=pw_hash,
                display_name=resolved_name,
            )
            pv = await self._repo.create_profile_version(
                sess,
                user_id=user.id,
                hours_per_week=dto.hours_per_week,
                weeks_available=dto.weeks_available,
                team_size=dto.team_size,
                compute_tier=dto.compute.value,
                goal=dto.goal,
                skills=dto.skills,
                interests=dto.interests,
            )
            profile = StudentProfile(
                user_id=user.id,
                profile_version=pv.version_num,
                skills=dto.skills,
                hours_per_week=dto.hours_per_week,
                weeks_available=dto.weeks_available,
                team_size=dto.team_size,
                compute=dto.compute,
                goal=dto.goal,
                interests=dto.interests,
            )
            return {
                "user": {
                    "id": user.id,
                    "email": user.email,
                    "display_name": user.display_name,
                },
                "profile_version_id": pv.id,
                "profile": profile.model_dump(mode="json"),
            }

    async def verify_credentials(self, dto: VerifyCredentialsDTO) -> dict[str, Any]:
        async with self._db.session() as sess:
            user = await self._repo.get_user_by_email(sess, dto.email)
            if user is None or not _PWD_HASHER.verify(dto.password, user.password_hash):
                raise UnauthorizedError("Invalid email or password")
            if not user.is_active:
                raise UnauthorizedError("User account is disabled")
            current = await self._repo.get_current_profile_row(sess, user.id)
            profile_payload = None
            pv_id = None
            if current is not None:
                pv, preset, skills, interests = current
                pv_id = pv.id
                profile_payload = StudentProfile(
                    user_id=user.id,
                    profile_version=pv.version_num,
                    skills=skills,
                    hours_per_week=pv.hours_per_week,
                    weeks_available=pv.weeks_available,
                    team_size=pv.team_size,
                    compute=ComputeTier(pv.compute_tier),
                    goal=GoalType(preset.goal_code),
                    interests=interests,
                ).model_dump(mode="json")
            return {
                "user": {"id": user.id, "email": user.email, "display_name": user.display_name},
                "profile_version_id": pv_id,
                "profile": profile_payload,
            }

    async def oauth_login_or_register(self, dto: OAuthUserDTO) -> dict[str, Any]:
        """Find an existing active OAuth account or provision one atomically with a v1 profile."""
        async with self._db.transaction() as sess:
            user = await self._repo.get_user_by_email(sess, dto.email)
            if user is not None:
                if not user.is_active:
                    raise UnauthorizedError("User account is disabled")
                current = await self._repo.get_current_profile_row(sess, user.id)
                profile_payload = None
                pv_id = None
                if current is not None:
                    pv, preset, skills, interests = current
                    pv_id = pv.id
                    profile_payload = StudentProfile(
                        user_id=user.id,
                        profile_version=pv.version_num,
                        skills=skills,
                        hours_per_week=pv.hours_per_week,
                        weeks_available=pv.weeks_available,
                        team_size=pv.team_size,
                        compute=ComputeTier(pv.compute_tier),
                        goal=GoalType(preset.goal_code),
                        interests=interests,
                    ).model_dump(mode="json")
                return {
                    "user": {"id": user.id, "email": user.email, "display_name": user.display_name},
                    "profile_version_id": pv_id,
                    "profile": profile_payload,
                }

            pw_hash = _PWD_HASHER.hash(secrets.token_urlsafe(32))
            user = await self._repo.create_user(
                sess,
                email=dto.email,
                password_hash=pw_hash,
                display_name=dto.display_name,
            )
            default_skills = ["python", "react"]
            pv = await self._repo.create_profile_version(
                sess,
                user_id=user.id,
                hours_per_week=10.0,
                weeks_available=12,
                team_size=2,
                compute_tier=ComputeTier.LAPTOP.value,
                goal=dto.goal,
                skills=default_skills,
                interests=[],
            )
            profile = StudentProfile(
                user_id=user.id,
                profile_version=pv.version_num,
                skills=default_skills,
                hours_per_week=10.0,
                weeks_available=12,
                team_size=2,
                compute=ComputeTier.LAPTOP,
                goal=dto.goal,
                interests=[],
            )
            return {
                "user": {
                    "id": user.id,
                    "email": user.email,
                    "display_name": user.display_name,
                },
                "profile_version_id": pv.id,
                "profile": profile.model_dump(mode="json"),
            }

    async def get_profile(self, user_id: str) -> dict[str, Any]:
        async with self._db.session() as sess:
            user = await self._repo.get_user_by_id(sess, user_id)
            if user is None or not user.is_active:
                raise UnauthorizedError("User account not found or inactive")
            row = await self._repo.get_current_profile_row(sess, user_id)
            if row is None:
                raise NotFoundError("Profile not found for user")
            pv, preset, skills, interests = row
            profile = StudentProfile(
                user_id=user_id,
                profile_version=pv.version_num,
                skills=skills,
                hours_per_week=pv.hours_per_week,
                weeks_available=pv.weeks_available,
                team_size=pv.team_size,
                compute=ComputeTier(pv.compute_tier),
                goal=GoalType(preset.goal_code),
                interests=interests,
            )
            return {
                "user": {
                    "id": user.id,
                    "email": user.email,
                    "display_name": user.display_name,
                },
                "profile_version_id": pv.id,
                "profile": profile.model_dump(mode="json"),
            }

    async def update_profile(self, user_id: str, dto: ProfileUpdateDTO) -> dict[str, Any]:
        """Atomically archive old profile version and write version N+1 + skills/interests."""
        async with self._db.transaction() as sess:
            user = await self._repo.get_user_by_id(sess, user_id)
            if user is None:
                raise NotFoundError("User not found")
            if dto.display_name and len(dto.display_name.strip()) >= 2:
                user.display_name = dto.display_name.strip()[:120]
            pv = await self._repo.create_profile_version(
                sess,
                user_id=user_id,
                hours_per_week=dto.hours_per_week,
                weeks_available=dto.weeks_available,
                team_size=dto.team_size,
                compute_tier=dto.compute.value,
                goal=dto.goal,
                skills=dto.skills,
                interests=dto.interests,
            )
            profile = StudentProfile(
                user_id=user_id,
                profile_version=pv.version_num,
                skills=dto.skills,
                hours_per_week=dto.hours_per_week,
                weeks_available=dto.weeks_available,
                team_size=dto.team_size,
                compute=dto.compute,
                goal=dto.goal,
                interests=dto.interests,
            )
            return {
                "user": {
                    "id": user.id,
                    "email": user.email,
                    "display_name": user.display_name,
                },
                "profile_version_id": pv.id,
                "profile": profile.model_dump(mode="json"),
            }


class IdeaVerdictService:
    """Handles ideas, version evolution, full verdict graph persistence, and versioned caching."""

    def __init__(
        self,
        db: DatabaseManager,
        cache: VersionedCache | None = None,
        idea_repo: IdeaVerdictRepository | None = None,
        profile_repo: UserProfileRepository | None = None,
    ) -> None:
        self._db = db
        self._cache = cache
        self._repo = idea_repo or IdeaVerdictRepository()
        self._profile_repo = profile_repo or UserProfileRepository()

    async def create_idea(self, dto: CreateIdeaDTO) -> dict[str, Any]:
        async with self._db.transaction() as sess:
            idea, ver = await self._repo.create_idea_with_v1(
                sess,
                user_id=dto.user_id,
                title=dto.title,
                origin=dto.origin,
                pitch_text=dto.pitch_text,
                target_user=dto.target_user,
                problem_statement=dto.problem_statement,
            )
            return {
                "idea_id": idea.id,
                "version_id": ver.id,
                "version_num": ver.version_num,
                "title": idea.title,
            }

    async def fork_idea_version(self, idea_id: str, dto: ForkIdeaVersionDTO) -> dict[str, Any]:
        async with self._db.transaction() as sess:
            ver = await self._repo.fork_version(
                sess,
                idea_id=idea_id,
                user_id=dto.user_id,
                pitch_text=dto.pitch_text,
                target_user=dto.target_user,
                problem_statement=dto.problem_statement,
                applied_whatif_change=dto.applied_whatif_change,
            )
            if ver is None:
                raise NotFoundError("Idea not found for user")
            return {
                "idea_id": idea_id,
                "version_id": ver.id,
                "version_num": ver.version_num,
                "applied_whatif_change": ver.applied_whatif_change,
            }

    async def persist_verdict(self, dto: PersistVerdictDTO) -> dict[str, Any]:
        """Atomically persist verdict + gates + 6 scores + sensitivity + what-ifs + cache."""
        vr = dto.verdict_result
        async with self._db.transaction() as sess:
            current_prof = await self._profile_repo.get_current_profile_row(sess, dto.user_id)
            if current_prof is None:
                raise NotFoundError("Active user profile not found")
            pv = current_prof[0]

            await self._repo.ensure_run_stub(
                sess,
                run_id=vr.run_id,
                user_id=dto.user_id,
                profile_version_id=pv.id,
                idea_version_id=dto.idea_version_id,
            )

            verdict_row = Verdict(
                idea_version_id=dto.idea_version_id,
                workflow_run_id=vr.run_id,
                verdict=vr.verdict.value,
                stability=vr.stability.value,
                weighted_score=vr.score,
                overall_confidence=vr.confidence,
                weakest_dimension=vr.weakest_dimension.value if vr.weakest_dimension else None,
                insufficiency_reason=vr.insufficiency_reason,
                engine_version=vr.versions.get("engine", "m11@v1"),
                rubric_bundle_version=vr.versions.get("rubrics", "r1"),
                t_go=vr.thresholds.get("T_go", 70.0),
                t_no=vr.thresholds.get("T_no", 50.0),
                floor_threshold=vr.thresholds.get("floor", 1.5),
            )

            gates = [
                VerdictGateResult(
                    verdict_id="",
                    gate_name=g.gate,
                    passed=g.passed,
                    failure_verdict=g.failure_verdict.value if g.failure_verdict else None,
                    detail_reason=g.reason,
                )
                for g in vr.gate_details
            ]

            dim_payload: list[tuple[DimensionScoreRow, list[str]]] = []
            for s in vr.scores:
                rubric = await self._repo.ensure_rubric(sess, s.dimension, s.rubric_version)
                row = DimensionScoreRow(
                    verdict_id="",
                    dimension_code=s.dimension.value,
                    rubric_id=rubric.id,
                    model_tag=s.model,
                    raw_score=s.score,
                    challenge_penalty=0.0,
                    final_score=s.score,
                    confidence=s.confidence,
                    reason=s.reason,
                    computed_features_json=s.features,
                    abstained=s.abstained,
                )
                dim_payload.append((row, s.evidence_ids))

            sens_rows = [
                VerdictSensitivityRun(
                    verdict_id="",
                    perturbation_kind=sr.perturbation,
                    target_dimension=sr.target_dimension.value,
                    perturbed_score=sr.perturbed_score,
                    perturbed_verdict=sr.perturbed_verdict.value,
                    flipped=sr.flipped,
                )
                for sr in vr.sensitivity.flip_triggers
            ]

            whatif_rows = [
                VerdictWhatIfProposal(
                    verdict_id="",
                    rank=idx,
                    proposed_change=wf.change,
                    target_dimension=wf.target_dimension.value,
                    required_score=wf.required_score,
                    projected_score=wf.new_score,
                    projected_verdict=wf.new_verdict.value,
                    projected_stability=wf.new_stability.value,
                )
                for idx, wf in enumerate(vr.what_would_make_go, start=1)
            ]

            saved = await self._repo.persist_full_verdict(
                sess,
                verdict_obj=verdict_row,
                gates=gates,
                dim_scores_payload=dim_payload,
                sens_runs=sens_rows,
                whatifs=whatif_rows,
            )

        active_kb = dto.kb_snapshot_version or (
            await self._cache.get_kb_snapshot_version() if self._cache is not None else "v1"
        )
        cache_key = build_verdict_cache_key(
            idea_text=dto.idea_text,
            profile_version=dto.profile_version,
            rubric_bundle_version=vr.versions.get("rubrics", "r1"),
            engine_version=vr.versions.get("engine", "m11@v1"),
            kb_snapshot_version=active_kb,
        )
        if self._cache is not None:
            await self._cache.set_json(cache_key, vr.model_dump(mode="json"), ttl_seconds=86400)

        return {"verdict_id": saved.id, "cache_key": cache_key}

    async def lookup_cached_verdict(
        self,
        *,
        idea_text: str,
        profile_version: int,
        rubric_bundle_version: str = "r1",
        engine_version: str = "m11@v1",
        kb_snapshot_version: str | None = None,
    ) -> dict[str, Any]:
        active_kb = kb_snapshot_version or (
            await self._cache.get_kb_snapshot_version() if self._cache is not None else "v1"
        )
        cache_key = build_verdict_cache_key(
            idea_text=idea_text,
            profile_version=profile_version,
            rubric_bundle_version=rubric_bundle_version,
            engine_version=engine_version,
            kb_snapshot_version=active_kb,
        )
        if self._cache is None:
            return {"cache_hit": False, "cache_key": cache_key, "verdict": None}
        payload, hit = await self._cache.get_json(cache_key)
        return {"cache_hit": hit, "cache_key": cache_key, "verdict": payload}

    async def list_ideas(self, user_id: str) -> list[dict[str, Any]]:
        async with self._db.session() as sess:
            return await self._repo.list_user_ideas(sess, user_id)

    async def get_versions(self, idea_id: str, user_id: str) -> list[dict[str, Any]]:
        async with self._db.session() as sess:
            versions = await self._repo.get_idea_versions_with_verdicts(sess, idea_id, user_id)
            if versions is None:
                raise NotFoundError("Idea not found")
            return versions

    async def compare(
        self,
        *,
        user_id: str,
        idea_a_id: str,
        idea_b_id: str,
    ) -> dict[str, Any]:
        vers_a = await self.get_versions(idea_a_id, user_id)
        vers_b = await self.get_versions(idea_b_id, user_id)
        return {
            "idea_a": {"idea_id": idea_a_id, "latest": vers_a[-1] if vers_a else None},
            "idea_b": {"idea_id": idea_b_id, "latest": vers_b[-1] if vers_b else None},
        }
