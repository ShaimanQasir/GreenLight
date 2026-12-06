"""Controller, routes, and entrypoint for M5 Tool Layer."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.parse import urlparse

import httpx
import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.responses import JSONResponse

from backend.shared.app_factory import create_pooled_http_client, create_service_app
from backend.shared.config import get_settings
from backend.shared.redis_client import SlidingWindowRateLimiter, VersionedCache
from backend.shared.responses import ExternalServiceError, ForbiddenError, ok
from backend.tools.schemas import FetchRequestDTO, LLMRelayRequestDTO
from backend.tools.service import ToolFetchService

router = APIRouter(tags=["tools"])

_LLM_RELAY_HOSTS = frozenset({"generativelanguage.googleapis.com", "api.groq.com"})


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


@router.post("/llm-relay")
async def relay_llm_call(dto: LLMRelayRequestDTO, request: Request) -> JSONResponse:
    """Single-egress HTTPS relay allowing only Gemini and Groq hosts inside strict NetPol."""
    host = (urlparse(str(dto.url)).hostname or "").lower()
    if host not in _LLM_RELAY_HOSTS:
        raise ForbiddenError(f"Host '{host}' is not allowed on /llm-relay")

    http_client: httpx.AsyncClient | None = getattr(request.app.state, "relay_http", None)
    try:
        if http_client is not None:
            resp = await http_client.post(
                str(dto.url),
                headers=dto.headers,
                json=dto.json_body,
                timeout=25.0,
            )
        else:
            async with httpx.AsyncClient(timeout=25.0) as owned:
                resp = await owned.post(str(dto.url), headers=dto.headers, json=dto.json_body)
    except httpx.HTTPError as exc:
        raise ExternalServiceError(f"LLM relay upstream failed for {host}: {exc}") from exc

    try:
        body = resp.json()
    except ValueError:
        body = {"error": {"message": resp.text[:400]}}
    return JSONResponse(status_code=resp.status_code, content=body)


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
        app.state.relay_http = client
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
