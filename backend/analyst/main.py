"""Routes, controller, and Dockerfile for M7 Niche & Trend Analyst."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.responses import JSONResponse

from backend.analyst.schemas import ComputeFeaturesRequestDTO
from backend.analyst.service import AnalystService
from backend.shared.app_factory import create_service_app
from backend.shared.config import get_settings
from backend.shared.database import DatabaseManager
from backend.shared.responses import ok

router = APIRouter(tags=["niche-analyst"])


def get_analyst(request: Request) -> AnalystService:
    return request.app.state.analyst_svc


@router.post("/refresh")
async def refresh_niches(svc: AnalystService = Depends(get_analyst)) -> JSONResponse:
    data = await svc.refresh_niches_and_gaps()
    return ok(data=data, message="Niches and gaps refreshed")


@router.get("/niches")
async def list_niches(svc: AnalystService = Depends(get_analyst)) -> JSONResponse:
    data = await svc.list_niches()
    return ok(data=data, message="Niches listed")


@router.post("/features")
async def compute_features(
    dto: ComputeFeaturesRequestDTO,
    svc: AnalystService = Depends(get_analyst),
) -> JSONResponse:
    data = await svc.compute_features(dto)
    return ok(data=data, message="Computed evidence features")


def build_analyst_app(*, db: DatabaseManager | None = None) -> FastAPI:
    cfg = get_settings()
    db_mgr = db or DatabaseManager(cfg.database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.analyst_svc = AnalystService(db_mgr)
        yield
        await db_mgr.dispose()

    async def readiness() -> dict[str, bool]:
        return {"postgres": await db_mgr.ping()}

    application = create_service_app(
        title="Greenlight Niche & Trend Analyst (M7)",
        version="1.0.0",
        readiness_check=readiness,
        lifespan=lifespan,
    )
    application.include_router(router)
    return application


app = build_analyst_app()
