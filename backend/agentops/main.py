"""Routes, entrypoint, and Dockerfile for M13 AgenticOps."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.responses import JSONResponse

from backend.agentops.service import AgentOpsService
from backend.shared.app_factory import create_pooled_http_client, create_service_app
from backend.shared.config import BaseServiceSettings, get_settings
from backend.shared.database import DatabaseManager
from backend.shared.responses import created, ok
from backend.shared.schemas import TraceRecord

router = APIRouter(tags=["agenticops"])


def get_ops_svc(request: Request) -> AgentOpsService:
    return request.app.state.ops_svc


@router.post("/trace")
async def write_trace(
    rec: TraceRecord,
    svc: AgentOpsService = Depends(get_ops_svc),
) -> JSONResponse:
    data = await svc.record_trace(rec)
    return created(data=data, message="Trace recorded")


@router.get("/runs/{run_id}/trace")
async def read_trace(
    run_id: str,
    svc: AgentOpsService = Depends(get_ops_svc),
) -> JSONResponse:
    data = await svc.get_run_trace(run_id)
    return ok(data=data, message="Run trace retrieved")


@router.get("/summary")
async def summary(svc: AgentOpsService = Depends(get_ops_svc)) -> JSONResponse:
    return ok(data=await svc.get_summary(), message="AgenticOps summary")


@router.post("/drift/compute")
async def compute_drift(svc: AgentOpsService = Depends(get_ops_svc)) -> JSONResponse:
    return ok(data=await svc.compute_drift_report(), message="Drift report computed")


@router.post("/eval/run")
async def run_eval(svc: AgentOpsService = Depends(get_ops_svc)) -> JSONResponse:
    return ok(data=await svc.run_evaluation_harness(), message="Evaluation harness completed")


def build_agentops_app(
    *,
    db: DatabaseManager | None = None,
    settings: BaseServiceSettings | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> FastAPI:
    cfg = settings or get_settings()
    db_mgr = db or DatabaseManager(cfg.database_url)
    owned_client = create_pooled_http_client(timeout=20.0) if http_client is None else None
    client = http_client or owned_client
    svc = AgentOpsService(db_mgr, settings=cfg, http_client=client)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.ops_svc = svc
        try:
            yield
        finally:
            if owned_client is not None:
                await owned_client.aclose()
            await db_mgr.dispose()

    async def readiness() -> dict[str, bool]:
        return {"postgres": await db_mgr.ping()}

    application = create_service_app(
        title="Greenlight AgenticOps (M13)",
        version="1.0.0",
        readiness_check=readiness,
        lifespan=lifespan,
        settings=cfg,
    )
    application.include_router(router)
    return application


app = build_agentops_app()
