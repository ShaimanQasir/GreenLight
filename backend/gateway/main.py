"""Entrypoint for M1 API Gateway microservice."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import redis.asyncio as aioredis
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.gateway.auth import TokenService
from backend.gateway.client import DownstreamClient
from backend.gateway.controller import GatewayController
from backend.gateway.middleware import GatewayAuthMiddleware
from backend.gateway.routes import router
from backend.shared.app_factory import create_pooled_http_client, create_service_app
from backend.shared.config import BaseServiceSettings, get_settings
from backend.shared.redis_client import SlidingWindowRateLimiter, VersionedCache


def build_gateway_app(
    *,
    redis_client: aioredis.Redis | None = None,
    http_client: httpx.AsyncClient | None = None,
    settings: BaseServiceSettings | None = None,
) -> FastAPI:
    cfg = settings or get_settings()
    r_client = redis_client or aioredis.from_url(cfg.redis_url, decode_responses=True)
    cache = VersionedCache(r_client)
    limiter = SlidingWindowRateLimiter(r_client)
    owned_client = create_pooled_http_client(timeout=25.0) if http_client is None else None
    client = http_client or owned_client
    downstream = DownstreamClient(settings=cfg, http_client=client)
    token_service = TokenService(redis_client=r_client, settings=cfg)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.rate_limiter = limiter
        app.state.token_service = token_service
        app.state.controller = GatewayController(
            downstream=downstream,
            redis_client=r_client,
            token_service=token_service,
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
        title="Greenlight API Gateway (M1)",
        version="1.0.0",
        readiness_check=readiness,
        lifespan=lifespan,
        enable_cors=False,
        settings=cfg,
    )
    application.state.token_service = token_service
    # Register AuthMiddleware before CORSMiddleware so CORS headers apply to 401 responses too.
    application.add_middleware(GatewayAuthMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Cache-Hit", "X-Request-ID"],
    )
    application.include_router(router)
    return application


app = build_gateway_app()
