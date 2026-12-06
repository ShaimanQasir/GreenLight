"""Routes, entrypoint, and Dockerfile for M9 Parallel Validation Agents."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.responses import JSONResponse

from backend.shared.app_factory import create_pooled_http_client, create_service_app
from backend.shared.config import BaseServiceSettings, get_settings
from backend.shared.responses import ok
from backend.validators.schemas import ValidateScoresRequestDTO
from backend.validators.service import ValidationScorersService

router = APIRouter(tags=["validation-agents"])


def get_validators_svc(request: Request) -> ValidationScorersService:
    return request.app.state.validators_svc


@router.post("/validate-scores")
async def validate_scores(
    dto: ValidateScoresRequestDTO,
    svc: ValidationScorersService = Depends(get_validators_svc),
) -> JSONResponse:
    res = await svc.score_all(dto)
    return ok(data=res, message="All 4 parallel validation agents completed")


def build_validators_app(
    *,
    http_client: httpx.AsyncClient | None = None,
    settings: BaseServiceSettings | None = None,
) -> FastAPI:
    cfg = settings or get_settings()
    owned_client = create_pooled_http_client(timeout=20.0) if http_client is None else None
    client = http_client or owned_client
    svc = ValidationScorersService(settings=cfg, http_client=client)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.validators_svc = svc
        try:
            yield
        finally:
            if owned_client is not None:
                await owned_client.aclose()

    application = create_service_app(
        title="Greenlight Validation Scorers (M9)",
        version="1.0.0",
        lifespan=lifespan,
        settings=cfg,
    )
    application.include_router(router)
    return application


app = build_validators_app()
