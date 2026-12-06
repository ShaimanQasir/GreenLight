"""Repository layer for 3NF PostgreSQL persistence in M2."""

from __future__ import annotations

from sqlalchemy import desc, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.profile.models import (
    CardChunk,
    Conversation,
    DimensionScoreEvidence,
    DimensionScoreRow,
    GoalWeightPreset,
    Idea,
    IdeaVersion,
    ProfileInterest,
    ProfileSkill,
    ProfileVersion,
    Rubric,
    SkillCatalog,
    User,
    Verdict,
    VerdictClaim,
    VerdictGateResult,
    VerdictSensitivityRun,
    VerdictWhatIfProposal,
    WorkflowRun,
)
from backend.shared.schemas import DimensionName, GoalType


class UserProfileRepository:
    """Data access for users, normalized skills, interests, and versioned profiles."""

    async def get_user_by_email(self, sess: AsyncSession, email: str) -> User | None:
        res = await sess.execute(select(User).where(User.email == email.lower()))
        return res.scalar_one_or_none()

    async def get_user_by_id(self, sess: AsyncSession, user_id: str) -> User | None:
        res = await sess.execute(select(User).where(User.id == user_id))
        return res.scalar_one_or_none()

    async def create_user(
        self,
        sess: AsyncSession,
        *,
        email: str,
        password_hash: str,
        display_name: str,
    ) -> User:
        user = User(email=email.lower(), password_hash=password_hash, display_name=display_name)
        sess.add(user)
        await sess.flush()
        return user

    async def ensure_goal_preset(self, sess: AsyncSession, goal: GoalType) -> GoalWeightPreset:
        res = await sess.execute(
            select(GoalWeightPreset).where(
                GoalWeightPreset.goal_code == goal.value,
                GoalWeightPreset.is_active.is_(True),
            )
        )
        existing = res.scalar_one_or_none()
        if existing is not None:
            return existing

        defaults = {
            GoalType.STARTUP: (25.0, 20.0, 20.0, 15.0, 15.0, 5.0),
            GoalType.PORTFOLIO: (15.0, 15.0, 15.0, 25.0, 10.0, 20.0),
            GoalType.COURSE_PROJECT: (10.0, 10.0, 15.0, 35.0, 10.0, 20.0),
        }
        for code, weights in defaults.items():
            row = await sess.execute(
                select(GoalWeightPreset).where(
                    GoalWeightPreset.goal_code == code.value,
                    GoalWeightPreset.version == "w1",
                )
            )
            if row.scalar_one_or_none() is None:
                sess.add(
                    GoalWeightPreset(
                        goal_code=code.value,
                        version="w1",
                        w_demand=weights[0],
                        w_competition=weights[1],
                        w_differentiation=weights[2],
                        w_feasibility=weights[3],
                        w_risk=weights[4],
                        w_learning=weights[5],
                        is_active=True,
                    )
                )
        await sess.flush()
        res2 = await sess.execute(
            select(GoalWeightPreset).where(
                GoalWeightPreset.goal_code == goal.value,
                GoalWeightPreset.is_active.is_(True),
            )
        )
        return res2.scalar_one()

    async def get_current_profile_row(
        self,
        sess: AsyncSession,
        user_id: str,
    ) -> tuple[ProfileVersion, GoalWeightPreset, list[str], list[str]] | None:
        res = await sess.execute(
            select(ProfileVersion, GoalWeightPreset)
            .join(GoalWeightPreset, ProfileVersion.goal_preset_id == GoalWeightPreset.id)
            .where(ProfileVersion.user_id == user_id, ProfileVersion.is_current.is_(True))
        )
        pair = res.first()
        if pair is None:
            return None
        pv, preset = pair[0], pair[1]

        skill_rows = await sess.execute(
            select(SkillCatalog.name)
            .join(ProfileSkill, ProfileSkill.skill_id == SkillCatalog.id)
            .where(ProfileSkill.profile_version_id == pv.id)
            .order_by(SkillCatalog.name)
        )
        interest_rows = await sess.execute(
            select(ProfileInterest.interest_tag)
            .where(ProfileInterest.profile_version_id == pv.id)
            .order_by(ProfileInterest.interest_tag)
        )
        return pv, preset, [r[0] for r in skill_rows.all()], [r[0] for r in interest_rows.all()]

    async def create_profile_version(
        self,
        sess: AsyncSession,
        *,
        user_id: str,
        hours_per_week: float,
        weeks_available: int,
        team_size: int,
        compute_tier: str,
        goal: GoalType,
        skills: list[str],
        interests: list[str],
    ) -> ProfileVersion:
        res_max = await sess.execute(
            select(ProfileVersion.version_num)
            .where(ProfileVersion.user_id == user_id)
            .order_by(desc(ProfileVersion.version_num))
            .limit(1)
        )
        last_ver = res_max.scalar_one_or_none() or 0

        await sess.execute(
            update(ProfileVersion)
            .where(ProfileVersion.user_id == user_id, ProfileVersion.is_current.is_(True))
            .values(is_current=False)
        )

        preset = await self.ensure_goal_preset(sess, goal)
        pv = ProfileVersion(
            user_id=user_id,
            version_num=last_ver + 1,
            hours_per_week=hours_per_week,
            weeks_available=weeks_available,
            team_size=team_size,
            compute_tier=compute_tier,
            goal_preset_id=preset.id,
            is_current=True,
        )
        sess.add(pv)
        await sess.flush()

        seen_skills: set[str] = set()
        for raw_skill in skills:
            clean = raw_skill.strip()
            if not clean:
                continue
            slug = clean.lower().replace(" ", "_")
            if slug in seen_skills:
                continue
            seen_skills.add(slug)

            s_res = await sess.execute(select(SkillCatalog).where(SkillCatalog.slug == slug))
            skill_obj = s_res.scalar_one_or_none()
            if skill_obj is None:
                skill_obj = SkillCatalog(slug=slug, name=clean)
                sess.add(skill_obj)
                await sess.flush()
            sess.add(ProfileSkill(profile_version_id=pv.id, skill_id=skill_obj.id, proficiency=3))

        seen_interests: set[str] = set()
        for raw_int in interests:
            tag = raw_int.strip().lower()
            if tag and tag not in seen_interests:
                seen_interests.add(tag)
                sess.add(ProfileInterest(profile_version_id=pv.id, interest_tag=tag))

        await sess.flush()
        return pv


class IdeaVerdictRepository:
    """Data access for ideas, versions, workflows, and normalized verdict graphs."""

    async def create_idea_with_v1(
        self,
        sess: AsyncSession,
        *,
        user_id: str,
        title: str,
        origin: str,
        pitch_text: str,
        target_user: str,
        problem_statement: str,
    ) -> tuple[Idea, IdeaVersion]:
        idea = Idea(user_id=user_id, title=title, origin=origin)
        sess.add(idea)
        await sess.flush()

        version = IdeaVersion(
            idea_id=idea.id,
            version_num=1,
            title_snapshot=title,
            pitch_text=pitch_text,
            target_user=target_user,
            problem_statement=problem_statement,
        )
        sess.add(version)
        sess.add(Conversation(user_id=user_id, idea_id=idea.id, title=title))
        await sess.flush()
        return idea, version

    async def fork_version(
        self,
        sess: AsyncSession,
        *,
        idea_id: str,
        user_id: str,
        pitch_text: str,
        target_user: str,
        problem_statement: str,
        applied_whatif_change: str,
    ) -> IdeaVersion | None:
        idea_res = await sess.execute(
            select(Idea).where(Idea.id == idea_id, Idea.user_id == user_id)
        )
        idea = idea_res.scalar_one_or_none()
        if idea is None:
            return None

        ver_res = await sess.execute(
            select(IdeaVersion)
            .where(IdeaVersion.idea_id == idea_id)
            .order_by(desc(IdeaVersion.version_num))
            .limit(1)
        )
        latest = ver_res.scalar_one()
        new_ver = IdeaVersion(
            idea_id=idea_id,
            version_num=latest.version_num + 1,
            parent_version_id=latest.id,
            primary_niche_id=latest.primary_niche_id,
            title_snapshot=idea.title,
            pitch_text=pitch_text,
            target_user=target_user or latest.target_user,
            problem_statement=problem_statement or latest.problem_statement,
            applied_whatif_change=applied_whatif_change,
        )
        sess.add(new_ver)
        await sess.flush()
        return new_ver

    async def ensure_rubric(
        self,
        sess: AsyncSession,
        dimension_code: DimensionName,
        version: str,
    ) -> Rubric:
        res = await sess.execute(
            select(Rubric).where(
                Rubric.dimension_code == dimension_code.value,
                Rubric.version == version,
            )
        )
        existing = res.scalar_one_or_none()
        if existing is not None:
            return existing
        rubric = Rubric(dimension_code=dimension_code.value, version=version)
        sess.add(rubric)
        await sess.flush()
        return rubric

    async def ensure_run_stub(
        self,
        sess: AsyncSession,
        *,
        run_id: str,
        user_id: str,
        profile_version_id: str,
        idea_version_id: str,
        workflow_type: str = "validate",
    ) -> WorkflowRun:
        res = await sess.execute(select(WorkflowRun).where(WorkflowRun.id == run_id))
        existing = res.scalar_one_or_none()
        if existing is not None:
            return existing
        run = WorkflowRun(
            id=run_id,
            user_id=user_id,
            profile_version_id=profile_version_id,
            idea_version_id=idea_version_id,
            workflow_type=workflow_type,
            status="completed",
            current_step="verdict_persisted",
        )
        sess.add(run)
        await sess.flush()
        return run

    async def persist_full_verdict(
        self,
        sess: AsyncSession,
        *,
        verdict_obj: Verdict,
        gates: list[VerdictGateResult],
        dim_scores_payload: list[tuple[DimensionScoreRow, list[str]]],
        sens_runs: list[VerdictSensitivityRun],
        whatifs: list[VerdictWhatIfProposal],
    ) -> Verdict:
        sess.add(verdict_obj)
        await sess.flush()

        for g in gates:
            g.verdict_id = verdict_obj.id
            sess.add(g)

        for row, evidence_chunk_ids in dim_scores_payload:
            row.verdict_id = verdict_obj.id
            sess.add(row)
            await sess.flush()
            for rank, chunk_id in enumerate(evidence_chunk_ids, start=1):
                chunk_exists = await sess.execute(
                    select(CardChunk.id).where(CardChunk.id == chunk_id)
                )
                if chunk_exists.scalar_one_or_none() is not None:
                    sess.add(
                        DimensionScoreEvidence(
                            dimension_score_id=row.id,
                            chunk_id=chunk_id,
                            relevance_rank=rank,
                        )
                    )
            sess.add(
                VerdictClaim(
                    verdict_id=verdict_obj.id,
                    dimension_code=row.dimension_code,
                    claim_text=row.reason,
                    status="supported",
                )
            )

        for sr in sens_runs:
            sr.verdict_id = verdict_obj.id
            sess.add(sr)

        for wf in whatifs:
            wf.verdict_id = verdict_obj.id
            sess.add(wf)

        await sess.flush()
        return verdict_obj

    async def list_user_ideas(self, sess: AsyncSession, user_id: str) -> list[dict[str, object]]:
        res = await sess.execute(
            select(Idea).where(Idea.user_id == user_id).order_by(desc(Idea.created_at))
        )
        ideas = res.scalars().all()
        items: list[dict[str, object]] = []
        for idea in ideas:
            ver_res = await sess.execute(
                select(IdeaVersion)
                .where(IdeaVersion.idea_id == idea.id)
                .order_by(desc(IdeaVersion.version_num))
                .limit(1)
            )
            latest_ver = ver_res.scalar_one_or_none()
            latest_verdict = None
            if latest_ver is not None:
                vrd_res = await sess.execute(
                    select(Verdict)
                    .where(Verdict.idea_version_id == latest_ver.id)
                    .order_by(desc(Verdict.created_at))
                    .limit(1)
                )
                latest_verdict = vrd_res.scalar_one_or_none()

            items.append(
                {
                    "id": idea.id,
                    "title": idea.title,
                    "origin": idea.origin,
                    "latest_version": latest_ver.version_num if latest_ver else 1,
                    "latest_version_id": latest_ver.id if latest_ver else None,
                    "verdict": latest_verdict.verdict if latest_verdict else None,
                    "stability": latest_verdict.stability if latest_verdict else None,
                    "score": latest_verdict.weighted_score if latest_verdict else None,
                    "created_at": idea.created_at.isoformat(),
                }
            )
        return items

    async def get_idea_versions_with_verdicts(
        self,
        sess: AsyncSession,
        idea_id: str,
        user_id: str,
    ) -> list[dict[str, object]] | None:
        idea_res = await sess.execute(
            select(Idea).where(Idea.id == idea_id, Idea.user_id == user_id)
        )
        if idea_res.scalar_one_or_none() is None:
            return None

        vers_res = await sess.execute(
            select(IdeaVersion)
            .where(IdeaVersion.idea_id == idea_id)
            .order_by(IdeaVersion.version_num)
        )
        out: list[dict[str, object]] = []
        for ver in vers_res.scalars().all():
            vrd_res = await sess.execute(
                select(Verdict)
                .where(Verdict.idea_version_id == ver.id)
                .order_by(desc(Verdict.created_at))
                .limit(1)
            )
            vrd = vrd_res.scalar_one_or_none()
            dims: list[dict[str, object]] = []
            if vrd is not None:
                dim_res = await sess.execute(
                    select(DimensionScoreRow).where(DimensionScoreRow.verdict_id == vrd.id)
                )
                dims = [
                    {
                        "dimension": d.dimension_code,
                        "score": d.final_score,
                        "confidence": d.confidence,
                        "reason": d.reason,
                    }
                    for d in dim_res.scalars().all()
                ]
            out.append(
                {
                    "version_id": ver.id,
                    "version_num": ver.version_num,
                    "pitch_text": ver.pitch_text,
                    "applied_whatif_change": ver.applied_whatif_change,
                    "verdict": vrd.verdict if vrd else None,
                    "stability": vrd.stability if vrd else None,
                    "score": vrd.weighted_score if vrd else None,
                    "confidence": vrd.overall_confidence if vrd else None,
                    "dimensions": dims,
                    "created_at": ver.created_at.isoformat(),
                }
            )
        return out
