"""Service, controller, routes, CLI, and Dockerfile for M4 Scout Agents."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.responses import JSONResponse

from backend.scouts.connectors import CONNECTOR_REGISTRY, M5ProxyClient
from backend.scouts.schemas import RawScoutItem, ScoutRequestDTO
from backend.shared.app_factory import create_pooled_http_client, create_service_app
from backend.shared.config import BaseServiceSettings, get_settings
from backend.shared.logging import debug_log
from backend.shared.responses import BadRequestError, ok


class ScoutService:
    """Runs multiple official source connectors concurrently via M5 with failure isolation."""

    def __init__(self, proxy: M5ProxyClient) -> None:
        self._proxy = proxy

    async def run_scouts(self, dto: ScoutRequestDTO) -> dict[str, Any]:
        unknown = [s for s in dto.sources if s.lower() not in CONNECTOR_REGISTRY]
        if unknown:
            raise BadRequestError(f"Unsupported scout source(s): {', '.join(unknown)}")

        async def _run_one(src: str) -> tuple[str, list[RawScoutItem], str | None]:
            fn = CONNECTOR_REGISTRY[src.lower()]
            try:
                rows = await fn(self._proxy, query=dto.query, limit=dto.limit_per_source)
                return src, rows, None
            except Exception as exc:
                return src, [], str(exc)

        results = await asyncio.gather(*[_run_one(s) for s in dto.sources])
        collected: list[dict[str, Any]] = []
        errors: dict[str, str] = {}
        counts: dict[str, int] = {}

        for src, rows, err in results:
            counts[src] = len(rows)
            if err is not None:
                errors[src] = err
            for r in rows:
                collected.append(r.model_dump(mode="json"))

        debug_log(
            "M4_SCOUTS",
            "SCOUT_BATCH",
            "Finished concurrent source scouts",
            debug=self._proxy.settings.debug,
            sources=",".join(dto.sources),
            total_fetched=len(collected),
            error_count=len(errors),
        )
        return {
            "items": collected,
            "counts": counts,
            "errors": errors,
            "total_fetched": len(collected),
        }


router = APIRouter(tags=["scouts"])


def get_scout_service(request: Request) -> ScoutService:
    return request.app.state.scout_service


@router.post("/scout")
async def trigger_scout(
    dto: ScoutRequestDTO,
    svc: ScoutService = Depends(get_scout_service),
) -> JSONResponse:
    data = await svc.run_scouts(dto)
    return ok(data=data, message="Scout collection completed")


def build_scouts_app(
    *,
    http_client: httpx.AsyncClient | None = None,
    settings: BaseServiceSettings | None = None,
) -> FastAPI:
    cfg = settings or get_settings()
    owned_client = create_pooled_http_client(timeout=20.0) if http_client is None else None
    client = http_client or owned_client
    proxy = M5ProxyClient(settings=cfg, http_client=client)
    svc = ScoutService(proxy)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.scout_service = svc
        try:
            yield
        finally:
            if owned_client is not None:
                await owned_client.aclose()

    application = create_service_app(
        title="Greenlight Scout Agents (M4)",
        version="1.0.0",
        lifespan=lifespan,
        settings=cfg,
    )
    application.include_router(router)
    return application


app = build_scouts_app()
