"""Routes, entrypoint, and Dockerfile for M8 Idea Generator Agents."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.responses import JSONResponse

from backend.ideation.schemas import ChallengeObjectionRequestDTO, IdeateDebateRequestDTO
from backend.ideation.service import IdeationService
from backend.shared.app_factory import create_pooled_http_client, create_service_app
from backend.shared.config import BaseServiceSettings, get_settings
from backend.shared.responses import ok

router = APIRouter(tags=["ideation"])


def get_ideation_svc(request: Request) -> IdeationService:
    return request.app.state.ideation_svc


@router.post("/debate")
async def run_debate(
    dto: IdeateDebateRequestDTO,
    svc: IdeationService = Depends(get_ideation_svc),
) -> JSONResponse:
    data = await svc.run_debate(dto)
    return ok(data=data, message="Discover debate completed")


@router.post("/challenge")
async def run_challenge(
    dto: ChallengeObjectionRequestDTO,
    svc: IdeationService = Depends(get_ideation_svc),
) -> JSONResponse:
    data = await svc.evaluate_challenge(dto)
    return ok(data=data, message="Challenge evaluated")


def build_ideation_app(
    *,
    settings: BaseServiceSettings | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> FastAPI:
    cfg = settings or get_settings()
    owned_client = create_pooled_http_client(timeout=20.0) if http_client is None else None
    client = http_client or owned_client
    svc = IdeationService(settings=cfg, http_client=client)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.ideation_svc = svc
        try:
            yield
        finally:
            if owned_client is not None:
                await owned_client.aclose()

    application = create_service_app(
        title="Greenlight Ideation & Skeptic Agents (M8)",
        version="1.0.0",
        lifespan=lifespan,
        settings=cfg,
    )
    application.include_router(router)
    return application


app = build_ideation_app()
