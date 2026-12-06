"""Entrypoint for M2 Profile, History & Versioned Cache microservice."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import redis.asyncio as aioredis
from fastapi import FastAPI

from backend.profile.controller import ProfileController
from backend.profile.routes import router
from backend.profile.services import IdeaVerdictService, ProfileService
from backend.shared.app_factory import create_service_app
from backend.shared.config import get_settings
from backend.shared.database import DatabaseManager
from backend.shared.redis_client import VersionedCache


def build_profile_app(
    *,
    db: DatabaseManager | None = None,
    redis_client: aioredis.Redis | None = None,
) -> FastAPI:
    settings = get_settings()
    db_mgr = db or DatabaseManager(settings.database_url)
    r_client = redis_client or aioredis.from_url(settings.redis_url, decode_responses=True)
    cache = VersionedCache(r_client)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.db = db_mgr
        app.state.cache = cache
        app.state.controller = ProfileController(
            ProfileService(db_mgr, cache=cache),
            IdeaVerdictService(db_mgr, cache=cache),
        )
        yield
        await db_mgr.dispose()

    async def readiness() -> dict[str, bool]:
        return {
            "postgres": await db_mgr.ping(),
            "redis": await cache.ping(),
        }

    application = create_service_app(
        title="Greenlight Profile & History (M2)",
        version="1.0.0",
        readiness_check=readiness,
        lifespan=lifespan,
    )
    application.include_router(router)
    return application


app = build_profile_app()
