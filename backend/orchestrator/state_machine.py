"""Async Discover & Validate state machines orchestrating M2..M13 cleanly."""

from __future__ import annotations

import asyncio
import json
import re
import time
import uuid
from datetime import UTC, datetime
from typing import Any

import httpx
import redis.asyncio as aioredis
from sqlalchemy import desc, select

from backend.orchestrator.schemas import (
    StartDiscoverDTO,
    StartValidateDTO,
    SubmitAnswerDTO,
    SubmitApprovalDTO,
    TriggerChallengeDTO,
    TriggerWhatIfDTO,
)
from backend.profile.models import (
    Approval,
    ClaimChallenge,
    DimensionScoreEvidence,
    DimensionScoreRow,
    Idea,
    IdeaVersion,
    ProfileVersion,
    RunClarification,
    Verdict,
    VerdictClaim,
    WorkflowRun,
)
from backend.shared.config import BaseServiceSettings, get_settings
from backend.shared.database import DatabaseManager
from backend.shared.logging import debug_log
from backend.shared.responses import ForbiddenError, NotFoundError
from backend.shared.schemas import (
    ComputeTier,
    DimensionName,
    GoalType,
    StudentProfile,
    TraceKind,
    TraceRecord,
    resolve_target_audience,
)

_HOURS_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|h)\b", re.IGNORECASE)
_SCOPE_TRIM_RE = re.compile(
    r"\b(narrow|trim|cut|scope|reduce|simplify|mvp|single|focus|smaller)\b",
    re.IGNORECASE,
)


def _derive_whatif_hours(
    baseline_hours: float,
    proposed_change: str,
    target_dimension: DimensionName,
    new_pitch_text: str | None = None,
) -> float:
    """Derive updated engineering-hour estimate from the proposed What-If change."""
    for text in (proposed_change, new_pitch_text or ""):
        m = _HOURS_RE.search(text)
        if m:
            parsed = float(m.group(1))
            return round(max(4.0, min(5000.0, parsed)), 1)
    if target_dimension == DimensionName.FEASIBILITY or _SCOPE_TRIM_RE.search(proposed_change):
        return round(max(12.0, baseline_hours * 0.75), 1)
    return round(baseline_hours, 1)


def _extract_pitch_hours(pitch_text: str, default_hours: float) -> float:
    """Extract explicit build-hour mention from an existing pitch if available."""
    m = _HOURS_RE.search(pitch_text)
    if m:
        parsed = float(m.group(1))
        if 4.0 <= parsed <= 5000.0:
            return round(parsed, 1)
    return round(default_hours, 1)


class OrchestratorService:
    """Supervisor running Discover, Validate, Challenge & What-If as testable state machines."""

    _RUN_CTX_TTL = 86400

    def __init__(
        self,
        *,
        db: DatabaseManager,
        redis_client: aioredis.Redis,
        http_client: httpx.AsyncClient | None = None,
        settings: BaseServiceSettings | None = None,
    ) -> None:
        self._db = db
        self._redis = redis_client
        self._http = http_client
        self._settings = settings or get_settings()
        self._run_context: dict[str, dict[str, Any]] = {}

    async def _save_run_context(self, run_id: str, ctx: dict[str, Any]) -> None:
        """Persist paused/in-flight workflow context to Redis with L1 mirror."""
        self._run_context[run_id] = ctx
        await self._redis.set(f"run:ctx:{run_id}", json.dumps(ctx), ex=self._RUN_CTX_TTL)

    async def _load_run_context(self, run_id: str) -> dict[str, Any] | None:
        """Load workflow context from L1 memory or Redis (survives restarts/replicas)."""
        cached = self._run_context.get(run_id)
        if cached is not None:
            return cached
        raw = await self._redis.get(f"run:ctx:{run_id}")
        if not raw:
            return None
        ctx = json.loads(raw)
        self._run_context[run_id] = ctx
        debug_log(
            "M3_ORCH",
            "CTX_HYDRATED",
            "Loaded persisted run context from Redis",
            debug=self._settings.debug,
            run_id=run_id,
        )
        return ctx

    async def _save_idea_context(
        self,
        idea_id: str,
        *,
        estimated_hours: float,
        target_user: str,
        run_id: str,
        evidence_meta: dict[str, Any] | None = None,
        profile: dict[str, Any] | None = None,
    ) -> None:
        payload: dict[str, Any] = {
            "estimated_hours": round(estimated_hours, 1),
            "target_user": target_user,
            "last_run_id": run_id,
        }
        if evidence_meta is not None:
            payload["evidence_meta"] = evidence_meta
        if profile is not None:
            payload["profile"] = profile
        await self._redis.set(f"idea:ctx:{idea_id}", json.dumps(payload), ex=self._RUN_CTX_TTL)

    async def _load_idea_context(self, idea_id: str) -> dict[str, Any]:
        raw = await self._redis.get(f"idea:ctx:{idea_id}")
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except ValueError:
            return {}

    @staticmethod
    def _next_step(ctx: dict[str, Any]) -> int:
        step = int(ctx.get("step", 0)) + 1
        ctx["step"] = step
        return step

    async def start_validate(self, dto: StartValidateDTO) -> tuple[dict[str, Any], bool]:
        run_id = str(uuid.uuid4())
        dbg = self._settings.debug
        debug_log(
            "M3_ORCH",
            "VALIDATE_START",
            "Starting validation workflow",
            debug=dbg,
            run_id=run_id,
            user_id=dto.user_id,
            title=dto.title,
        )

        # 1. Input guardrail rail (M12)
        t_guard = time.perf_counter()
        guard = await self._call_json(
            "POST",
            f"{self._settings.m12_critic_url}/guard/input",
            {"text": f"{dto.title}. {dto.pitch_text}"},
        )
        guard_ms = (time.perf_counter() - t_guard) * 1000
        clean_pitch = guard["data"]["clean_text"]
        guard_safe = bool(guard["data"].get("safe", True))

        # 2. Check versioned Redis verdict cache (M2)
        t_cache = time.perf_counter()
        cache_res = await self._call_json(
            "GET",
            f"{self._settings.m2_profile_url}/internal/verdicts/cache",
            params={
                "idea_text": clean_pitch,
                "profile_version": dto.profile.profile_version,
            },
        )
        cache_ms = (time.perf_counter() - t_cache) * 1000
        if cache_res["data"].get("cache_hit") and cache_res["data"].get("verdict"):
            cached_verdict = cache_res["data"]["verdict"]
            async with self._db.transaction() as sess:
                sess.add(
                    WorkflowRun(
                        id=run_id,
                        user_id=dto.user_id,
                        profile_version_id=dto.profile_version_id,
                        workflow_type="validate",
                        status="completed",
                        current_step="cache_hit",
                        cache_hit=True,
                        completed_at=datetime.now(UTC),
                    )
                )
            await self._emit_trace(
                run_id,
                step_id=1,
                agent="m12_input_guard",
                kind=TraceKind.TOOL_CALL,
                tool="m12_guard_input",
                output=f"safe={guard_safe}",
                latency_ms=guard_ms,
            )
            await self._emit_trace(
                run_id,
                step_id=2,
                agent="m2_verdict_cache",
                kind=TraceKind.TOOL_CALL,
                tool="m2_cache_lookup",
                output="cache_hit",
                cache_hit=True,
                latency_ms=cache_ms,
            )
            await self._emit_event(
                run_id,
                {"run_id": run_id, "step": "cache_hit", "status": "completed", "cache_hit": True},
            )
            debug_log(
                "M3_ORCH",
                "CACHE_HIT",
                "Returned cached verdict immediately",
                debug=dbg,
                run_id=run_id,
            )
            return {
                "run_id": run_id,
                "status": "completed",
                "cache_hit": True,
                "verdict": cached_verdict,
            }, True

        # 3. Create idea + v1 + workflow_run atomically via M2 + DB
        idea_created = await self._call_json(
            "POST",
            f"{self._settings.m2_profile_url}/internal/ideas",
            {
                "user_id": dto.user_id,
                "title": dto.title,
                "origin": "own",
                "pitch_text": dto.pitch_text,
                "target_user": dto.target_user,
                "problem_statement": dto.problem_statement,
            },
        )
        idea_id = idea_created["data"]["idea_id"]
        idea_version_id = idea_created["data"]["version_id"]

        # 4. Identify gate-impacting clarifying questions (U5)
        questions: list[dict[str, str]] = []
        if not dto.skip_clarification:
            if not dto.target_user.strip():
                questions.append(
                    {
                        "key": "target_user",
                        "question": "Who is the primary target user segment for this tool?",
                        "dimension": "differentiation",
                        "rationale": "Duplicate gate compares target users against incumbents.",
                    }
                )
            if dto.estimated_hours is None:
                questions.append(
                    {
                        "key": "estimated_hours",
                        "question": "Roughly how many engineering hours will your MVP take?",
                        "dimension": "feasibility",
                        "rationale": "Feasibility gate compares build hours vs free hours.",
                    }
                )

        async with self._db.transaction() as sess:
            sess.add(
                WorkflowRun(
                    id=run_id,
                    user_id=dto.user_id,
                    profile_version_id=dto.profile_version_id,
                    idea_version_id=idea_version_id,
                    workflow_type="validate",
                    status="awaiting_clarification" if questions else "running",
                    current_step="clarify" if questions else "evidence",
                )
            )
            await sess.flush()
            for idx, q in enumerate(questions, start=1):
                sess.add(
                    RunClarification(
                        run_id=run_id,
                        question_order=idx,
                        question_text=q["question"],
                        target_dimension=q["dimension"],
                        impact_rationale=q["rationale"],
                    )
                )

        ctx: dict[str, Any] = {
            "dto": dto.model_dump(mode="json"),
            "clean_pitch": clean_pitch,
            "idea_id": idea_id,
            "idea_version_id": idea_version_id,
            "step": 2,
            "cost_usd": 0.0,
        }
        await self._save_run_context(run_id, ctx)

        await self._emit_trace(
            run_id,
            step_id=1,
            agent="m12_input_guard",
            kind=TraceKind.TOOL_CALL,
            tool="m12_guard_input",
            output=f"safe={guard_safe}",
            latency_ms=guard_ms,
        )
        await self._emit_trace(
            run_id,
            step_id=2,
            agent="m2_verdict_cache",
            kind=TraceKind.TOOL_CALL,
            tool="m2_cache_lookup",
            output="cache_miss",
            cache_hit=False,
            latency_ms=cache_ms,
        )

        if questions:
            await self._emit_event(
                run_id,
                {
                    "run_id": run_id,
                    "step": "awaiting_clarification",
                    "status": "awaiting_clarification",
                },
            )
            debug_log(
                "M3_ORCH",
                "CLARIFY_PAUSE",
                "Paused for gate-impacting clarifications",
                debug=dbg,
                run_id=run_id,
                questions=len(questions),
            )
            return {
                "run_id": run_id,
                "idea_id": idea_id,
                "status": "awaiting_clarification",
                "clarifications": questions,
            }, False

        return await self._continue_validate(run_id), False

    async def submit_answers(self, run_id: str, dto: SubmitAnswerDTO) -> dict[str, Any]:
        ctx = await self._load_run_context(run_id)
        if ctx is None:
            raise NotFoundError("Run context not found")
        if ctx["dto"]["user_id"] != dto.user_id:
            raise ForbiddenError("Not authorized for this run")

        async with self._db.transaction() as sess:
            run = (
                await sess.execute(select(WorkflowRun).where(WorkflowRun.id == run_id))
            ).scalar_one()
            clars = (
                (
                    await sess.execute(
                        select(RunClarification).where(RunClarification.run_id == run_id)
                    )
                )
                .scalars()
                .all()
            )
            for cl in clars:
                ans = (
                    dto.answers.get(cl.target_dimension)
                    or dto.answers.get(f"q{cl.question_order}")
                    or next(iter(dto.answers.values()))
                )
                cl.answer_text = ans
                cl.status = "answered"
                cl.answered_at = datetime.now(UTC)

            if "target_user" in dto.answers:
                ctx["dto"]["target_user"] = dto.answers["target_user"]
            if "estimated_hours" in dto.answers:
                try:
                    ctx["dto"]["estimated_hours"] = float(dto.answers["estimated_hours"])
                except ValueError:
                    ctx["dto"]["estimated_hours"] = 80.0
            run.status = "running"
            run.current_step = "evidence"

        await self._save_run_context(run_id, ctx)
        debug_log(
            "M3_ORCH",
            "CLARIFY_RESUME",
            "Resuming validation after user answers",
            debug=self._settings.debug,
            run_id=run_id,
        )
        return await self._continue_validate(run_id)

    async def submit_approval(self, run_id: str, dto: SubmitApprovalDTO) -> dict[str, Any]:
        ctx = await self._load_run_context(run_id)
        if ctx is None:
            raise NotFoundError("Run context not found")
        if ctx["dto"]["user_id"] != dto.user_id:
            raise ForbiddenError("Not authorized for this run")

        async with self._db.transaction() as sess:
            run = (
                await sess.execute(select(WorkflowRun).where(WorkflowRun.id == run_id))
            ).scalar_one()
            app_row = (
                await sess.execute(select(Approval).where(Approval.run_id == run_id))
            ).scalar_one_or_none()
            if app_row is not None:
                app_row.decision = "approved" if dto.approved else "declined"
                app_row.decided_at = datetime.now(UTC)

            if not dto.approved:
                run.status = "aborted"
                run.current_step = "budget_declined"
                run.completed_at = datetime.now(UTC)
                await self._emit_event(
                    run_id,
                    {"run_id": run_id, "step": "budget_declined", "status": "aborted"},
                )
                debug_log(
                    "M3_ORCH",
                    "BUDGET_DECLINED",
                    "Deep scout declined by user; run aborted",
                    debug=self._settings.debug,
                    run_id=run_id,
                )
                return {
                    "run_id": run_id,
                    "idea_id": ctx["idea_id"],
                    "status": "aborted",
                    "reason": "Expensive deep search declined by user",
                }
            run.status = "running"
            run.current_step = "evidence_approved"
            ctx["dto"]["simulate_expensive_scout"] = False
            ctx["approved_deep_scout"] = True

        await self._save_run_context(run_id, ctx)
        debug_log(
            "M3_ORCH",
            "BUDGET_APPROVED",
            "Resuming validation with approved deep scout",
            debug=self._settings.debug,
            run_id=run_id,
        )
        return await self._continue_validate(run_id)

    async def _continue_validate(self, run_id: str) -> dict[str, Any]:
        ctx = await self._load_run_context(run_id)
        if ctx is None:
            raise NotFoundError("Run context not found")
        raw_dto = ctx["dto"]
        dto = StartValidateDTO(**raw_dto)
        idea_id = ctx["idea_id"]
        idea_version_id = ctx["idea_version_id"]
        dbg = self._settings.debug

        # Step: Retrieve KB evidence (M6)
        await self._emit_event(
            run_id,
            {
                "run_id": run_id,
                "step": "kb_search_started",
                "message": "NODE 04 · Searching pgvector + GIN market index...",
            },
        )
        t0 = time.perf_counter()
        search_res = await self._call_json(
            "POST",
            f"{self._settings.m6_rag_url}/search",
            {"query": f"{dto.title} {dto.pitch_text}", "top_k": 8},
        )
        evidence = search_res["data"]
        await self._emit_trace(
            run_id,
            step_id=self._next_step(ctx),
            agent="m6_kb_retriever",
            kind=TraceKind.TOOL_CALL,
            tool="m6_search",
            output=f"hits={len(evidence)}",
            latency_ms=(time.perf_counter() - t0) * 1000,
            cache_hit=(search_res.get("headers", {}).get("x-cache-hit") == "true"),
        )
        await self._emit_event(
            run_id,
            {
                "run_id": run_id,
                "step": "evidence_retrieved",
                "count": len(evidence),
                "message": f"NODE 04 · Grounded {len(evidence)} market excerpts",
            },
        )

        # Check budget if deep scout triggered or evidence thin
        need_deep = dto.simulate_expensive_scout or (
            len({e["source"] for e in evidence}) < 2 and not ctx.get("approved_deep_scout")
        )
        if need_deep and dto.simulate_expensive_scout:
            t_b = time.perf_counter()
            budget_res = await self._call_json(
                "POST",
                f"{self._settings.m12_critic_url}/budget/check",
                {
                    "current_cost_usd": ctx.get("cost_usd", 0.0),
                    "projected_additional_usd": 0.08,
                    "tokens_used": 2000,
                    "pages_fetched": 6,
                },
            )
            req_app = bool(budget_res["data"].get("approval_required"))
            await self._emit_trace(
                run_id,
                step_id=self._next_step(ctx),
                agent="m12_budget_gate",
                kind=TraceKind.DECISION,
                tool="m12_budget_check",
                output=f"approval_required={req_app}",
                latency_ms=(time.perf_counter() - t_b) * 1000,
            )
            if req_app:
                async with self._db.transaction() as sess:
                    run = (
                        await sess.execute(select(WorkflowRun).where(WorkflowRun.id == run_id))
                    ).scalar_one()
                    run.status = "awaiting_approval"
                    run.current_step = "budget_approval"
                    sess.add(
                        Approval(
                            run_id=run_id,
                            action_type="deep_scout",
                            reason="Deep multi-source search estimated at +$0.08 above soft cap",
                            estimated_cost_usd=0.08,
                            current_spend_usd=ctx.get("cost_usd", 0.0),
                        )
                    )
                await self._save_run_context(run_id, ctx)
                await self._emit_event(
                    run_id,
                    {"run_id": run_id, "step": "budget_approval", "status": "awaiting_approval"},
                )
                debug_log(
                    "M3_ORCH",
                    "BUDGET_PAUSE",
                    "Paused for user budget approval",
                    debug=dbg,
                    run_id=run_id,
                )
                return {
                    "run_id": run_id,
                    "idea_id": idea_id,
                    "status": "awaiting_approval",
                    "evidence": evidence,
                    "approval": {
                        "action": "deep_scout",
                        "estimated_cost_usd": 0.08,
                        "message": "Approve deep search across HN, GitHub & YC Directory (+$0.08)?",
                    },
                }

        scout_evidence: list[dict[str, Any]] = []
        scout_counts: dict[str, int] = {}
        if ctx.get("approved_deep_scout") or len(evidence) < 3:
            await self._emit_event(
                run_id,
                {
                    "run_id": run_id,
                    "step": "scout_started",
                    "message": "NODE 05 · Fetching live HN, GitHub & YC Directory signals...",
                },
            )
            t_scout = time.perf_counter()
            try:
                scouted = await self._call_json(
                    "POST",
                    f"{self._settings.m4_scouts_url}/scout",
                    {
                        "query": dto.title,
                        "sources": ["hn", "github", "yc"],
                        "limit_per_source": 3,
                    },
                )
                scout_items = scouted["data"].get("items", [])
                scout_counts = dict(scouted["data"].get("counts") or {})
                scout_evidence = [
                    {
                        "evidence_id": str(item.get("external_id") or f"scout_{idx}"),
                        "card_id": str(item.get("external_id") or f"scout_{idx}"),
                        "source": str(item.get("platform") or "web"),
                        "title": str(item.get("title") or ""),
                        "quote": str(item.get("summary") or item.get("raw_text") or "")[:260],
                        "url": str(item.get("url") or ""),
                        "retrieved_at": str(
                            item.get("fetched_at") or item.get("published_at") or ""
                        ),
                    }
                    for idx, item in enumerate(scout_items)
                ]
                if scout_items:
                    await self._call_json(
                        "POST",
                        f"{self._settings.m6_rag_url}/ingest",
                        {"source_platform": "on_demand", "items": scout_items},
                    )
                    search_res2 = await self._call_json(
                        "POST",
                        f"{self._settings.m6_rag_url}/search",
                        {"query": f"{dto.title} {dto.pitch_text}", "top_k": 8},
                    )
                    evidence = search_res2["data"]
                await self._emit_trace(
                    run_id,
                    step_id=self._next_step(ctx),
                    agent="m4_deep_scout",
                    kind=TraceKind.TOOL_CALL,
                    tool="m4_scout_ingest",
                    output=f"fetched={len(scout_items)} refreshed_evidence={len(evidence)}",
                    latency_ms=(time.perf_counter() - t_scout) * 1000,
                )
                await self._emit_event(
                    run_id,
                    {
                        "run_id": run_id,
                        "step": "scout_completed",
                        "count": len(scout_evidence),
                        "message": (
                            f"NODE 05 · Fetched {len(scout_evidence)} live web items (HN/GitHub/YC)"
                        ),
                    },
                )
            except Exception as exc:
                err_msg = str(exc)
                debug_log(
                    "M3_ORCH",
                    "SCOUT_ERR",
                    "Deep scout failed; continuing with existing evidence",
                    debug=dbg,
                    run_id=run_id,
                    error=err_msg,
                )
                await self._emit_trace(
                    run_id,
                    step_id=self._next_step(ctx),
                    agent="m4_deep_scout",
                    kind=TraceKind.TOOL_CALL,
                    tool="m4_scout_ingest",
                    output="fallback_to_existing_evidence",
                    error=err_msg,
                    latency_ms=(time.perf_counter() - t_scout) * 1000,
                )
                await self._emit_event(
                    run_id,
                    {"run_id": run_id, "step": "deep_scout_warning", "error": err_msg},
                )

        # Step: Quantitative features (M7)
        await self._emit_event(
            run_id,
            {
                "run_id": run_id,
                "step": "features_started",
                "message": "NODE 06 · Computing complaint density & schedule margin...",
            },
        )
        t_feat = time.perf_counter()
        feat_res = await self._call_json(
            "POST",
            f"{self._settings.m7_analyst_url}/features",
            {
                "idea_text": dto.pitch_text,
                "target_user": dto.target_user,
                "evidence": evidence,
            },
        )
        features = feat_res["data"]
        est_hours = float(dto.estimated_hours or 80.0)
        features["estimated_hours"] = est_hours
        await self._emit_trace(
            run_id,
            step_id=self._next_step(ctx),
            agent="m7_feature_extractor",
            kind=TraceKind.TOOL_CALL,
            tool="m7_features",
            output=(
                f"n_sources={features.get('n_sources', 0)} "
                f"n_platforms={features.get('n_platforms', 0)}"
            ),
            latency_ms=(time.perf_counter() - t_feat) * 1000,
        )

        # Step: 4 Parallel Validation Scorers (M9 -> M10)
        await self._emit_event(
            run_id,
            {
                "run_id": run_id,
                "step": "scoring_started",
                "message": "NODE 07 · Running 6-factor local GGUF model evaluation...",
            },
        )
        t_sc = time.perf_counter()
        val_res = await self._call_json(
            "POST",
            f"{self._settings.m9_validators_url}/validate-scores",
            {
                "idea_text": dto.pitch_text,
                "profile": dto.profile.model_dump(mode="json"),
                "evidence": evidence,
                "features": features,
            },
        )
        scores = val_res["data"]["scores"]
        tele = val_res["data"]["telemetry"]
        ctx["cost_usd"] = round(float(ctx.get("cost_usd", 0.0)) + float(tele["total_cost_usd"]), 6)
        await self._emit_trace(
            run_id,
            step_id=self._next_step(ctx),
            agent="m9_parallel_scorers",
            kind=TraceKind.LLM_CALL,
            tokens_in=tele["total_tokens_in"],
            tokens_out=tele["total_tokens_out"],
            cost_usd=tele["total_cost_usd"],
            latency_ms=(time.perf_counter() - t_sc) * 1000,
        )

        # Step: Deterministic Verdict Engine (M11)
        await self._emit_event(
            run_id,
            {
                "run_id": run_id,
                "step": "verdict_started",
                "message": "NODE 08 · Evaluating hard gates & 14 sensitivity stress-tests...",
            },
        )
        t_vrd = time.perf_counter()
        evidence_meta_payload = {
            "n_sources": features.get("n_sources", 0),
            "n_platforms": features.get("n_platforms", 0),
            "estimated_hours": est_hours,
            "legal_or_safety_blocker": False,
            "same_user_clone": bool(features.get("same_user_clone_candidate")),
            "duplicate_card_id": features.get("same_user_clone_candidate"),
        }
        verdict_req_payload = {
            "idea_id": idea_id,
            "version": 1,
            "run_id": run_id,
            "profile": dto.profile.model_dump(mode="json"),
            "scores": scores,
            "evidence_meta": evidence_meta_payload,
        }
        verdict_res = await self._call_json(
            "POST",
            f"{self._settings.m11_verdict_url}/verdict",
            verdict_req_payload,
        )
        verdict_data = verdict_res["data"]
        await self._emit_trace(
            run_id,
            step_id=self._next_step(ctx),
            agent="m11_verdict_engine",
            kind=TraceKind.DECISION,
            tool="m11_verdict",
            input_text=json.dumps(verdict_req_payload),
            output=f"{verdict_data['verdict']} ({verdict_data.get('score')})",
            latency_ms=(time.perf_counter() - t_vrd) * 1000,
        )

        # Step: Persist full verdict graph + cache in M2
        t_persist = time.perf_counter()
        await self._call_json(
            "POST",
            f"{self._settings.m2_profile_url}/internal/verdicts",
            {
                "user_id": dto.user_id,
                "profile_version": dto.profile.profile_version,
                "idea_version_id": idea_version_id,
                "idea_text": ctx.get("clean_pitch") or f"{dto.title}. {dto.pitch_text}",
                "verdict_result": verdict_data,
            },
        )
        await self._emit_trace(
            run_id,
            step_id=self._next_step(ctx),
            agent="m2_persist_verdict",
            kind=TraceKind.TOOL_CALL,
            tool="m2_save_verdict",
            output=f"idea_version_id={idea_version_id}",
            latency_ms=(time.perf_counter() - t_persist) * 1000,
        )

        ctx["estimated_hours"] = est_hours
        await self._save_run_context(run_id, ctx)
        await self._save_idea_context(
            idea_id,
            estimated_hours=est_hours,
            target_user=dto.target_user,
            run_id=run_id,
            evidence_meta=evidence_meta_payload,
            profile=dto.profile.model_dump(mode="json"),
        )

        async with self._db.transaction() as sess:
            run = (
                await sess.execute(select(WorkflowRun).where(WorkflowRun.id == run_id))
            ).scalar_one()
            run.status = "completed"
            run.current_step = "completed"
            run.completed_at = datetime.now(UTC)

        await self._emit_event(
            run_id,
            {"run_id": run_id, "step": "completed", "status": "completed", "verdict": verdict_data},
        )
        debug_log(
            "M3_ORCH",
            "VALIDATE_DONE",
            "Validation completed",
            debug=dbg,
            run_id=run_id,
            idea_id=idea_id,
            verdict=verdict_data["verdict"],
            score=verdict_data.get("score"),
        )
        return {
            "run_id": run_id,
            "idea_id": idea_id,
            "idea_version_id": idea_version_id,
            "status": "completed",
            "cache_hit": False,
            "verdict": verdict_data,
            "evidence": evidence,
            "scout_evidence": scout_evidence,
            "scout_counts": scout_counts,
            "telemetry": tele,
        }

    async def run_discover(self, dto: StartDiscoverDTO) -> dict[str, Any]:
        run_id = str(uuid.uuid4())
        dbg = self._settings.debug
        default_audience = resolve_target_audience(dto.profile.goal)

        async with self._db.transaction() as sess:
            sess.add(
                WorkflowRun(
                    id=run_id,
                    user_id=dto.user_id,
                    profile_version_id=dto.profile_version_id,
                    workflow_type="discover",
                    status="running",
                    current_step="niches",
                )
            )

        t_niches = time.perf_counter()
        niches_res = await self._call_json("GET", f"{self._settings.m7_analyst_url}/niches")
        niches = niches_res["data"]
        await self._emit_trace(
            run_id,
            step_id=1,
            agent="m7_niche_list",
            kind=TraceKind.TOOL_CALL,
            tool="m7_list_niches",
            output=f"niches={len(niches)}",
            latency_ms=(time.perf_counter() - t_niches) * 1000,
        )

        q = dto.niche_wish.strip() or (niches[0]["slug"] if niches else "devtools")
        t_search = time.perf_counter()
        ev_res = await self._call_json(
            "POST",
            f"{self._settings.m6_rag_url}/search",
            {"query": q, "top_k": 10},
        )
        ev_pool = ev_res["data"]
        await self._emit_trace(
            run_id,
            step_id=2,
            agent="m6_discover_search",
            kind=TraceKind.TOOL_CALL,
            tool="m6_search",
            output=f"evidence_pool={len(ev_pool)}",
            cache_hit=(ev_res.get("headers", {}).get("x-cache-hit") == "true"),
            latency_ms=(time.perf_counter() - t_search) * 1000,
        )

        t_debate = time.perf_counter()
        debate_res = await self._call_json(
            "POST",
            f"{self._settings.m8_ideation_url}/debate",
            {
                "profile": dto.profile.model_dump(mode="json"),
                "niche_wish": q,
                "niches": niches,
                "evidence_pool": ev_pool,
                "max_rounds": 3,
                "max_candidates": dto.max_candidates,
            },
        )
        debate_data = debate_res["data"]
        survivors = debate_data["survivors"]
        await self._emit_trace(
            run_id,
            step_id=3,
            agent="m8_ideation_debate",
            kind=TraceKind.LLM_CALL,
            tool="m8_debate",
            output=f"survivors={len(survivors)} dropped={len(debate_data.get('dropped', []))}",
            tokens_in=int(debate_data.get("tokens_total", 0)),
            cost_usd=float(debate_data.get("cost_total", 0.0)),
            latency_ms=(time.perf_counter() - t_debate) * 1000,
        )

        # Serialize candidate validations through the single-locked local GGUF scorer
        # so queued /score requests never stack past validators/orchestrator HTTP timeouts.
        sem = asyncio.Semaphore(1)

        async def _validate_candidate(cand: dict[str, Any]) -> dict[str, Any]:
            target_user = str(cand.get("target_user") or "").strip() or default_audience
            async with sem:
                val_out = await self.start_validate(
                    StartValidateDTO(
                        user_id=dto.user_id,
                        profile_version_id=dto.profile_version_id,
                        profile=dto.profile,
                        title=cand["title"],
                        pitch_text=cand["pitch_text"],
                        target_user=target_user,
                        estimated_hours=float(cand.get("estimated_hours", 80.0)),
                        skip_clarification=True,
                    )
                )
            payload = val_out[0]
            return {
                "idea_id": payload.get("idea_id"),
                "title": cand["title"],
                "pitch_text": cand["pitch_text"],
                "verdict": payload["verdict"],
            }

        ranked = list(await asyncio.gather(*(_validate_candidate(cand) for cand in survivors)))

        ranked.sort(key=lambda r: float(r["verdict"].get("score", 0.0)), reverse=True)
        async with self._db.transaction() as sess:
            run = (
                await sess.execute(select(WorkflowRun).where(WorkflowRun.id == run_id))
            ).scalar_one()
            run.status = "completed"
            run.current_step = "completed"
            run.completed_at = datetime.now(UTC)

        debug_log(
            "M3_ORCH",
            "DISCOVER_DONE",
            "Completed Discover workflow",
            debug=dbg,
            run_id=run_id,
            goal=dto.profile.goal.value,
            ranked=len(ranked),
            dropped=len(debate_data.get("dropped", [])),
        )
        return {
            "run_id": run_id,
            "status": "completed",
            "ranked_ideas": ranked,
            "dropped_by_skeptic": debate_data["dropped"],
            "debate_log": debate_data["debate_log"],
        }

    async def challenge_claim(self, idea_id: str, dto: TriggerChallengeDTO) -> dict[str, Any]:
        run_id = str(uuid.uuid4())
        dbg = self._settings.debug

        # Ensure a parent WorkflowRun row exists so challenge trace steps persist in DB cleanly
        has_run = False
        async with self._db.transaction() as sess:
            pv = (
                await sess.execute(
                    select(ProfileVersion)
                    .where(ProfileVersion.user_id == dto.user_id)
                    .order_by(desc(ProfileVersion.version_num))
                    .limit(1)
                )
            ).scalar_one_or_none()
            if pv is not None:
                sess.add(
                    WorkflowRun(
                        id=run_id,
                        user_id=dto.user_id,
                        profile_version_id=pv.id,
                        workflow_type="challenge",
                        status="running",
                        current_step="challenge",
                    )
                )
                has_run = True

        t_search = time.perf_counter()
        search_res = await self._call_json(
            "POST",
            f"{self._settings.m6_rag_url}/search",
            {"query": f"{dto.claim_text} {dto.counter_hint}", "top_k": 5},
        )
        ev_pool = search_res["data"]
        if has_run:
            await self._emit_trace(
                run_id,
                step_id=1,
                agent="m6_challenge_search",
                kind=TraceKind.TOOL_CALL,
                tool="m6_search",
                output=f"counter_evidence={len(ev_pool)}",
                latency_ms=(time.perf_counter() - t_search) * 1000,
            )

        t_chal = time.perf_counter()
        chal_res = await self._call_json(
            "POST",
            f"{self._settings.m8_ideation_url}/challenge",
            {
                "claim_id": dto.claim_id or f"claim_{dto.dimension.value}",
                "dimension": dto.dimension.value,
                "claim_text": dto.claim_text,
                "counter_hint": dto.counter_hint,
                "evidence_pool": ev_pool,
            },
        )
        outcome = chal_res["data"]
        if has_run:
            await self._emit_trace(
                run_id,
                step_id=2,
                agent="m8_skeptic_critic",
                kind=TraceKind.DECISION,
                tool="m8_challenge",
                output=f"{outcome['critic_decision']} delta={outcome['score_delta']}",
                latency_ms=(time.perf_counter() - t_chal) * 1000,
            )

        # Persist challenge audit record cleanly before stateless M11 recalculation
        refreshed_verdict: dict[str, Any] | None = None
        recalc_target: dict[str, Any] | None = None
        async with self._db.transaction() as sess:
            ver_row = (
                await sess.execute(
                    select(IdeaVersion)
                    .where(IdeaVersion.idea_id == idea_id)
                    .order_by(desc(IdeaVersion.version_num))
                    .limit(1)
                )
            ).scalar_one_or_none()
            if ver_row is not None:
                vrd = (
                    await sess.execute(
                        select(Verdict)
                        .where(Verdict.idea_version_id == ver_row.id)
                        .order_by(desc(Verdict.created_at))
                        .limit(1)
                    )
                ).scalar_one_or_none()
                if vrd is not None:
                    claim = (
                        await sess.execute(
                            select(VerdictClaim)
                            .where(
                                VerdictClaim.verdict_id == vrd.id,
                                VerdictClaim.dimension_code == dto.dimension.value,
                            )
                            .limit(1)
                        )
                    ).scalar_one_or_none()
                    if claim is not None:
                        delta = float(outcome.get("score_delta", 0.0))
                        claim.status = "penalized" if delta < 0 else "defended"
                        sess.add(
                            ClaimChallenge(
                                claim_id=claim.id,
                                workflow_run_id=vrd.workflow_run_id,
                                skeptic_argument=outcome["skeptic_argument"],
                                critic_decision=outcome["critic_decision"],
                                score_delta=outcome["score_delta"],
                                confidence_delta=outcome["confidence_delta"],
                                critic_rationale=outcome["critic_rationale"],
                            )
                        )
                        await sess.flush()

                    dim_rows = (
                        await sess.execute(
                            select(DimensionScoreRow).where(DimensionScoreRow.verdict_id == vrd.id)
                        )
                    ).scalars().all()
                    penalized_rows = (
                        await sess.execute(
                            select(VerdictClaim.dimension_code, ClaimChallenge.id)
                            .join(ClaimChallenge, ClaimChallenge.claim_id == VerdictClaim.id)
                            .where(
                                VerdictClaim.verdict_id == vrd.id,
                                ClaimChallenge.critic_decision == "penalized",
                            )
                        )
                    ).all()
                    accepted_counts: dict[str, int] = {}
                    for dim_code, _cid in penalized_rows:
                        accepted_counts[dim_code] = accepted_counts.get(dim_code, 0) + 1

                    if len(dim_rows) == 6:
                        dim_order = {d.value: idx for idx, d in enumerate(DimensionName)}
                        ordered_dim_rows = sorted(
                            dim_rows,
                            key=lambda r: dim_order.get(r.dimension_code, 99),
                        )
                        raw_scores_payload: list[dict[str, Any]] = []
                        ev_map: dict[str, list[str]] = {}
                        for dr in ordered_dim_rows:
                            ev_ids = list(
                                (
                                    await sess.execute(
                                        select(DimensionScoreEvidence.chunk_id)
                                        .where(DimensionScoreEvidence.dimension_score_id == dr.id)
                                        .order_by(DimensionScoreEvidence.relevance_rank)
                                    )
                                )
                                .scalars()
                                .all()
                            )
                            ev_map[dr.dimension_code] = ev_ids
                            raw_scores_payload.append(
                                {
                                    "dimension": dr.dimension_code,
                                    "score": dr.raw_score,
                                    "confidence": dr.confidence,
                                    "evidence_ids": ev_ids,
                                    "features": dr.computed_features_json or {},
                                    "reason": dr.reason,
                                    "rubric_version": f"{dr.dimension_code}@v1",
                                    "model": dr.model_tag,
                                    "abstained": dr.abstained,
                                }
                            )
                        recalc_target = {
                            "verdict_id": vrd.id,
                            "version_num": ver_row.version_num,
                            "workflow_run_id": vrd.workflow_run_id,
                            "raw_scores": raw_scores_payload,
                            "accepted_counts": accepted_counts,
                            "total_evidence": sum(len(v) for v in ev_map.values()),
                        }
            if has_run:
                w_run = (
                    await sess.execute(select(WorkflowRun).where(WorkflowRun.id == run_id))
                ).scalar_one_or_none()
                if w_run is not None:
                    w_run.status = "completed"
                    w_run.current_step = "completed"
                    w_run.completed_at = datetime.now(UTC)

        if recalc_target is not None:
            idea_ctx = await self._load_idea_context(idea_id)
            ev_meta = idea_ctx.get("evidence_meta") or {
                "n_sources": max(3, int(recalc_target["total_evidence"])),
                "n_platforms": 2,
                "estimated_hours": float(idea_ctx.get("estimated_hours", 80.0)),
                "legal_or_safety_blocker": False,
                "same_user_clone": False,
            }
            prof_payload = idea_ctx.get("profile")
            if not prof_payload:
                prof_res = await self._call_json(
                    "GET",
                    f"{self._settings.m2_profile_url}/internal/profiles/{dto.user_id}",
                )
                prof_payload = prof_res["data"]["profile"]

            recalc_res = await self._call_json(
                "POST",
                f"{self._settings.m11_verdict_url}/verdict",
                {
                    "idea_id": idea_id,
                    "version": recalc_target["version_num"],
                    "run_id": recalc_target["workflow_run_id"],
                    "profile": prof_payload,
                    "scores": recalc_target["raw_scores"],
                    "evidence_meta": ev_meta,
                    "accepted_challenges": recalc_target["accepted_counts"],
                },
            )
            refreshed_verdict = recalc_res["data"]
            if refreshed_verdict is not None:
                async with self._db.transaction() as sess:
                    vrd_upd = (
                        await sess.execute(
                            select(Verdict).where(Verdict.id == recalc_target["verdict_id"])
                        )
                    ).scalar_one_or_none()
                    if vrd_upd is not None:
                        vrd_upd.verdict = refreshed_verdict["verdict"]
                        vrd_upd.stability = refreshed_verdict["stability"]
                        vrd_upd.weighted_score = refreshed_verdict["score"]
                        vrd_upd.overall_confidence = refreshed_verdict["confidence"]
                        vrd_upd.weakest_dimension = refreshed_verdict.get("weakest_dimension")
                        vrd_upd.insufficiency_reason = refreshed_verdict.get("insufficiency_reason")
                        by_dim = {s["dimension"]: s for s in refreshed_verdict.get("scores", [])}
                        dim_rows_upd = (
                            await sess.execute(
                                select(DimensionScoreRow).where(
                                    DimensionScoreRow.verdict_id == vrd_upd.id
                                )
                            )
                        ).scalars().all()
                        accepted_map = recalc_target["accepted_counts"]
                        for dr in dim_rows_upd:
                            upd = by_dim.get(dr.dimension_code)
                            if upd is not None:
                                dr.final_score = float(upd["score"])
                                dr.challenge_penalty = round(
                                    max(0.0, dr.raw_score - dr.final_score),
                                    2,
                                )
                                if accepted_map.get(dr.dimension_code, 0) > 0:
                                    dr.confidence = float(upd["confidence"])

        debug_log(
            "M3_ORCH",
            "CHALLENGE_DONE",
            "Completed adversarial claim challenge",
            debug=dbg,
            run_id=run_id,
            idea_id=idea_id,
            decision=outcome["critic_decision"],
        )
        return {
            "run_id": run_id,
            "idea_id": idea_id,
            "verdict": refreshed_verdict,
            **outcome,
        }

    async def apply_whatif(self, idea_id: str, dto: TriggerWhatIfDTO) -> dict[str, Any]:
        dbg = self._settings.debug
        async with self._db.session() as sess:
            idea = (
                await sess.execute(
                    select(Idea).where(Idea.id == idea_id, Idea.user_id == dto.user_id)
                )
            ).scalar_one_or_none()
            if idea is None:
                raise NotFoundError("Idea not found")
            ver = (
                await sess.execute(
                    select(IdeaVersion)
                    .where(IdeaVersion.idea_id == idea_id)
                    .order_by(desc(IdeaVersion.version_num))
                    .limit(1)
                )
            ).scalar_one()

        new_pitch = dto.new_pitch_text or (
            f"{ver.pitch_text} [Applied What-If: {dto.proposed_change}]"
        )
        t_fork = time.perf_counter()
        forked = await self._call_json(
            "POST",
            f"{self._settings.m2_profile_url}/internal/ideas/{idea_id}/versions",
            {
                "user_id": dto.user_id,
                "pitch_text": new_pitch,
                "target_user": ver.target_user,
                "problem_statement": ver.problem_statement,
                "applied_whatif_change": dto.proposed_change,
            },
        )
        fork_ms = (time.perf_counter() - t_fork) * 1000
        v2_id = forked["data"]["version_id"]
        v2_num = forked["data"]["version_num"]

        prof_res = await self._call_json(
            "GET",
            f"{self._settings.m2_profile_url}/internal/profiles/{dto.user_id}",
        )
        prof_dict = prof_res["data"]["profile"]
        profile_version_id = prof_res["data"]["profile_version_id"]
        profile = StudentProfile(
            user_id=dto.user_id,
            profile_version=prof_dict["profile_version"],
            skills=prof_dict["skills"],
            hours_per_week=prof_dict["hours_per_week"],
            weeks_available=prof_dict["weeks_available"],
            team_size=prof_dict["team_size"],
            compute=ComputeTier(prof_dict["compute"]),
            goal=GoalType(prof_dict["goal"]),
            interests=prof_dict["interests"],
        )

        run_id = str(uuid.uuid4())
        async with self._db.transaction() as sess:
            sess.add(
                WorkflowRun(
                    id=run_id,
                    user_id=dto.user_id,
                    profile_version_id=profile_version_id,
                    idea_version_id=v2_id,
                    workflow_type="whatif",
                    status="running",
                    current_step="whatif_evidence",
                )
            )
        await self._emit_trace(
            run_id,
            step_id=1,
            agent="m2_fork_version",
            kind=TraceKind.TOOL_CALL,
            tool="m2_create_version",
            output=f"version={v2_num}",
            latency_ms=fork_ms,
        )

        # Search using clean domain keywords so bracket metadata never pollutes embeddings
        search_query = dto.new_pitch_text or f"{idea.title} {ver.pitch_text} {dto.proposed_change}"
        t_search = time.perf_counter()
        search_res = await self._call_json(
            "POST",
            f"{self._settings.m6_rag_url}/search",
            {"query": search_query, "top_k": 8},
        )
        ev = search_res["data"]
        await self._emit_trace(
            run_id,
            step_id=2,
            agent="m6_whatif_search",
            kind=TraceKind.TOOL_CALL,
            tool="m6_search",
            output=f"hits={len(ev)}",
            cache_hit=(search_res.get("headers", {}).get("x-cache-hit") == "true"),
            latency_ms=(time.perf_counter() - t_search) * 1000,
        )

        t_feat = time.perf_counter()
        feat = (
            await self._call_json(
                "POST",
                f"{self._settings.m7_analyst_url}/features",
                {"idea_text": new_pitch, "target_user": ver.target_user, "evidence": ev},
            )
        )["data"]

        # Derive true baseline & updated engineering hours dynamically (no hardcoded 75.0)
        prior_ctx = await self._load_idea_context(idea_id)
        avail_hours = profile.hours_per_week * profile.weeks_available * profile.team_size
        default_baseline = min(80.0, round(avail_hours * 0.75, 1))
        baseline_hours = float(
            prior_ctx.get("estimated_hours")
            or _extract_pitch_hours(ver.pitch_text, default_baseline)
        )
        est_hours = _derive_whatif_hours(
            baseline_hours,
            dto.proposed_change,
            dto.target_dimension,
            dto.new_pitch_text,
        )
        feat["estimated_hours"] = est_hours
        feat["whatif_applied"] = True
        feat["whatif_target_dimension"] = dto.target_dimension.value
        feat["whatif_proposed_change"] = dto.proposed_change
        await self._emit_trace(
            run_id,
            step_id=3,
            agent="m7_whatif_features",
            kind=TraceKind.TOOL_CALL,
            tool="m7_features",
            output=f"baseline_h={baseline_hours} updated_h={est_hours}",
            latency_ms=(time.perf_counter() - t_feat) * 1000,
        )

        # Let M9 -> M10 score authentically using updated scope/hours/rationale (no blind +1.0 hack)
        t_scores = time.perf_counter()
        val_res = await self._call_json(
            "POST",
            f"{self._settings.m9_validators_url}/validate-scores",
            {
                "idea_text": new_pitch,
                "profile": profile.model_dump(mode="json"),
                "evidence": ev,
                "features": feat,
            },
        )
        scores = val_res["data"]["scores"]
        tele = val_res["data"]["telemetry"]
        await self._emit_trace(
            run_id,
            step_id=4,
            agent="m9_whatif_scorers",
            kind=TraceKind.LLM_CALL,
            tokens_in=tele["total_tokens_in"],
            tokens_out=tele["total_tokens_out"],
            cost_usd=tele["total_cost_usd"],
            latency_ms=(time.perf_counter() - t_scores) * 1000,
        )

        t_vrd = time.perf_counter()
        v2_ev_meta = {
            "n_sources": feat.get("n_sources", 0),
            "n_platforms": feat.get("n_platforms", 0),
            "estimated_hours": est_hours,
            "legal_or_safety_blocker": False,
            "same_user_clone": bool(feat.get("same_user_clone_candidate")),
            "duplicate_card_id": feat.get("same_user_clone_candidate"),
        }
        verdict_v2_payload = {
            "idea_id": idea_id,
            "version": v2_num,
            "run_id": run_id,
            "profile": profile.model_dump(mode="json"),
            "scores": scores,
            "evidence_meta": v2_ev_meta,
        }
        verdict_v2 = (
            await self._call_json(
                "POST",
                f"{self._settings.m11_verdict_url}/verdict",
                verdict_v2_payload,
            )
        )["data"]
        await self._emit_trace(
            run_id,
            step_id=5,
            agent="m11_whatif_verdict",
            kind=TraceKind.DECISION,
            tool="m11_verdict",
            input_text=json.dumps(verdict_v2_payload),
            output=f"v{v2_num} {verdict_v2['verdict']} ({verdict_v2.get('score')})",
            latency_ms=(time.perf_counter() - t_vrd) * 1000,
        )

        await self._call_json(
            "POST",
            f"{self._settings.m2_profile_url}/internal/verdicts",
            {
                "user_id": dto.user_id,
                "profile_version": profile.profile_version,
                "idea_version_id": v2_id,
                "idea_text": new_pitch,
                "verdict_result": verdict_v2,
            },
        )
        await self._save_idea_context(
            idea_id,
            estimated_hours=est_hours,
            target_user=ver.target_user,
            run_id=run_id,
            evidence_meta=v2_ev_meta,
            profile=profile.model_dump(mode="json"),
        )
        async with self._db.transaction() as sess:
            run = (
                await sess.execute(select(WorkflowRun).where(WorkflowRun.id == run_id))
            ).scalar_one()
            run.status = "completed"
            run.current_step = "completed"
            run.completed_at = datetime.now(UTC)

        debug_log(
            "M3_ORCH",
            "WHATIF_DONE",
            "Computed authentic What-If re-score",
            debug=dbg,
            run_id=run_id,
            idea_id=idea_id,
            version=v2_num,
            estimated_hours=est_hours,
            verdict=verdict_v2["verdict"],
            score=verdict_v2.get("score"),
        )
        return {
            "idea_id": idea_id,
            "version_id": v2_id,
            "version": v2_num,
            "verdict": verdict_v2,
        }

    async def get_run_status(self, run_id: str, user_id: str) -> dict[str, Any]:
        async with self._db.session() as sess:
            run = (
                await sess.execute(select(WorkflowRun).where(WorkflowRun.id == run_id))
            ).scalar_one_or_none()
            if run is None:
                raise NotFoundError("Workflow run not found")
            if run.user_id != user_id:
                raise ForbiddenError("Access denied to workflow run")
            return {
                "run_id": run.id,
                "workflow_type": run.workflow_type,
                "status": run.status,
                "current_step": run.current_step,
                "cache_hit": run.cache_hit,
                "started_at": run.started_at.isoformat(),
                "completed_at": run.completed_at.isoformat() if run.completed_at else None,
            }

    async def _emit_event(self, run_id: str, payload: dict[str, Any]) -> None:
        try:
            await self._redis.publish(f"run:events:{run_id}", json.dumps(payload))
        except Exception as exc:
            debug_log(
                "M3_ORCH",
                "SSE_ERR",
                "Failed to publish SSE workflow event",
                debug=self._settings.debug,
                run_id=run_id,
                error=str(exc),
            )

    async def _emit_trace(
        self,
        run_id: str,
        *,
        step_id: int,
        agent: str,
        kind: TraceKind,
        tool: str | None = None,
        input_text: str = "",
        output: str = "",
        tokens_in: int = 0,
        tokens_out: int = 0,
        cost_usd: float = 0.0,
        latency_ms: float = 0.0,
        cache_hit: bool = False,
        error: str | None = None,
    ) -> None:
        rec = TraceRecord(
            run_id=run_id,
            step_id=step_id,
            agent=agent,
            kind=kind,
            tool=tool,
            input=input_text,
            output=output,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=cost_usd,
            latency_ms=round(latency_ms, 2),
            cache_hit=cache_hit,
            error=error,
            ts=datetime.now(UTC),
        )
        try:
            await self._call_json(
                "POST",
                f"{self._settings.m13_agentops_url}/trace",
                rec.model_dump(mode="json"),
            )
        except Exception as exc:
            debug_log(
                "M3_ORCH",
                "TRACE_ERR",
                "Failed to emit M13 trace step",
                debug=self._settings.debug,
                run_id=run_id,
                step_id=step_id,
                agent=agent,
                error=str(exc),
            )

    async def _call_json(
        self,
        method: str,
        url: str,
        json_body: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        if self._http is not None:
            resp = await self._http.request(
                method,
                url,
                json=json_body,
                params=params,
                timeout=420.0,
            )
        else:
            async with httpx.AsyncClient(timeout=420.0) as client:
                resp = await client.request(method, url, json=json_body, params=params)
        elapsed_ms = (time.perf_counter() - t0) * 1000
        debug_log(
            "M3_ORCH",
            "RPC_CALL",
            f"{method} {url}",
            debug=self._settings.debug,
            status=resp.status_code,
            elapsed_ms=elapsed_ms,
        )
        resp.raise_for_status()
        body = resp.json()
        body["headers"] = {k.lower(): v for k, v in resp.headers.items()}
        return body
