"""Controller, routes, and entrypoint for M5 Tool Layer."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.responses import JSONResponse

from backend.shared.app_factory import create_pooled_http_client, create_service_app
from backend.shared.config import get_settings
from backend.shared.redis_client import SlidingWindowRateLimiter, VersionedCache
from backend.shared.responses import ok
from backend.tools.schemas import FetchRequestDTO
from backend.tools.service import ToolFetchService

router = APIRouter(tags=["tools"])


def get_fetch_service(request: Request) -> ToolFetchService:
    return request.app.state.fetch_service


@router.post("/fetch")
async def fetch_url(
    dto: FetchRequestDTO,
    svc: ToolFetchService = Depends(get_fetch_service),
) -> JSONResponse:
    data, cache_hit = await svc.fetch(dto)
    return ok(
        data=data,
        message="Fetched from cache" if cache_hit else "Fetched upstream via M5",
        headers={"X-Cache-Hit": "true" if cache_hit else "false"},
    )


def build_tools_app(
    *,
    redis_client: aioredis.Redis | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> FastAPI:
    cfg = get_settings()
    r_client = redis_client or aioredis.from_url(cfg.redis_url, decode_responses=True)
    cache = VersionedCache(r_client)
    limiter = SlidingWindowRateLimiter(r_client)
    owned_client = (
        create_pooled_http_client(timeout=15.0, follow_redirects=True)
        if http_client is None
        else None
    )
    client = http_client or owned_client

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.fetch_service = ToolFetchService(
            cache=cache,
            rate_limiter=limiter,
            http_client=client,
            settings=cfg,
        )
        try:
            yield
        finally:
            if owned_client is not None:
                await owned_client.aclose()

    async def readiness() -> dict[str, bool]:
        return {"redis": await cache.ping()}

    application = create_service_app(
        title="Greenlight Tool Layer (M5)",
        version="1.0.0",
        readiness_check=readiness,
        lifespan=lifespan,
        settings=cfg,
    )
    application.include_router(router)
    return application


app = build_tools_app()
