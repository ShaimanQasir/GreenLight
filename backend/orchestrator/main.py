"""Routes, entrypoint, and Dockerfile for M3 Orchestrator."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, FastAPI, Query, Request
from fastapi.responses import JSONResponse

from backend.orchestrator.schemas import (
    StartDiscoverDTO,
    StartValidateDTO,
    SubmitAnswerDTO,
    SubmitApprovalDTO,
    TriggerChallengeDTO,
    TriggerWhatIfDTO,
)
from backend.orchestrator.state_machine import OrchestratorService
from backend.shared.app_factory import create_pooled_http_client, create_service_app
from backend.shared.config import BaseServiceSettings, get_settings
from backend.shared.database import DatabaseManager
from backend.shared.responses import ok

router = APIRouter(tags=["orchestrator"])


def get_orch(request: Request) -> OrchestratorService:
    return request.app.state.orch_svc


@router.post("/internal/validate")
async def start_validate(
    dto: StartValidateDTO,
    svc: OrchestratorService = Depends(get_orch),
) -> JSONResponse:
    data, cache_hit = await svc.start_validate(dto)
    return ok(
        data=data,
        message="Validate workflow progressed",
        headers={"X-Cache-Hit": "true" if cache_hit else "false"},
    )


@router.post("/internal/discover")
async def start_discover(
    dto: StartDiscoverDTO,
    svc: OrchestratorService = Depends(get_orch),
) -> JSONResponse:
    data = await svc.run_discover(dto)
    return ok(data=data, message="Discover workflow completed")


@router.get("/internal/runs/{run_id}")
async def get_run(
    run_id: str,
    user_id: str = Query(...),
    svc: OrchestratorService = Depends(get_orch),
) -> JSONResponse:
    return ok(data=await svc.get_run_status(run_id, user_id), message="Run retrieved")


@router.post("/internal/runs/{run_id}/answer")
async def answer_run(
    run_id: str,
    dto: SubmitAnswerDTO,
    svc: OrchestratorService = Depends(get_orch),
) -> JSONResponse:
    return ok(data=await svc.submit_answers(run_id, dto), message="Clarification processed")


@router.post("/internal/runs/{run_id}/approve")
async def approve_run(
    run_id: str,
    dto: SubmitApprovalDTO,
    svc: OrchestratorService = Depends(get_orch),
) -> JSONResponse:
    return ok(data=await svc.submit_approval(run_id, dto), message="Approval processed")


@router.post("/internal/ideas/{idea_id}/challenge")
async def challenge_idea(
    idea_id: str,
    dto: TriggerChallengeDTO,
    svc: OrchestratorService = Depends(get_orch),
) -> JSONResponse:
    return ok(data=await svc.challenge_claim(idea_id, dto), message="Challenge completed")


@router.post("/internal/ideas/{idea_id}/whatif")
async def whatif_idea(
    idea_id: str,
    dto: TriggerWhatIfDTO,
    svc: OrchestratorService = Depends(get_orch),
) -> JSONResponse:
    return ok(data=await svc.apply_whatif(idea_id, dto), message="What-if version computed")


def build_orchestrator_app(
    *,
    db: DatabaseManager | None = None,
    redis_client: aioredis.Redis | None = None,
    http_client: httpx.AsyncClient | None = None,
    settings: BaseServiceSettings | None = None,
) -> FastAPI:
    cfg = settings or get_settings()
    db_mgr = db or DatabaseManager(cfg.database_url)
    r_client = redis_client or aioredis.from_url(cfg.redis_url, decode_responses=True)
    owned_client = create_pooled_http_client(timeout=30.0) if http_client is None else None
    client = http_client or owned_client
    svc = OrchestratorService(
        db=db_mgr,
        redis_client=r_client,
        http_client=client,
        settings=cfg,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.orch_svc = svc
        try:
            yield
        finally:
            if owned_client is not None:
                await owned_client.aclose()
            await db_mgr.dispose()

    async def readiness() -> dict[str, bool]:
        return {"postgres": await db_mgr.ping()}

    application = create_service_app(
        title="Greenlight Orchestrator (M3)",
        version="1.0.0",
        readiness_check=readiness,
        lifespan=lifespan,
        settings=cfg,
    )
    application.include_router(router)
    return application


app = build_orchestrator_app()
