"""Routes, entrypoint, and Dockerfile for M12 Critic & Guardrails."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.responses import JSONResponse

from backend.critic.schemas import (
    BudgetCheckRequestDTO,
    ClaimCheckRequestDTO,
    InputGuardRequestDTO,
)
from backend.critic.service import CriticService
from backend.shared.app_factory import create_pooled_http_client, create_service_app
from backend.shared.config import BaseServiceSettings, get_settings
from backend.shared.responses import ok

router = APIRouter(tags=["critic-guardrails"])


def get_critic(request: Request) -> CriticService:
    return request.app.state.critic_svc


@router.post("/guard/input")
async def guard_input(
    dto: InputGuardRequestDTO,
    svc: CriticService = Depends(get_critic),
) -> JSONResponse:
    return ok(data=svc.inspect_user_input(dto.text), message="Input inspected")


@router.post("/check")
async def check_claims(
    dto: ClaimCheckRequestDTO,
    svc: CriticService = Depends(get_critic),
) -> JSONResponse:
    res = await svc.check_claims(dto)
    return ok(data=res, message="Claims verified against evidence")


@router.post("/budget/check")
async def check_budget(
    dto: BudgetCheckRequestDTO,
    svc: CriticService = Depends(get_critic),
) -> JSONResponse:
    return ok(data=svc.check_budget(dto), message="Budget status checked")


def build_critic_app(
    *,
    http_client: httpx.AsyncClient | None = None,
    settings: BaseServiceSettings | None = None,
) -> FastAPI:
    cfg = settings or get_settings()
    owned_client = create_pooled_http_client(timeout=10.0) if http_client is None else None
    client = http_client or owned_client
    svc = CriticService(settings=cfg, http_client=client)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.critic_svc = svc
        try:
            yield
        finally:
            if owned_client is not None:
                await owned_client.aclose()

    application = create_service_app(
        title="Greenlight Critic & Guardrails (M12)",
        version="1.0.0",
        lifespan=lifespan,
        settings=cfg,
    )
    application.include_router(router)
    return application


app = build_critic_app()
