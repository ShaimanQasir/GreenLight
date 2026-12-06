"""Shared FastAPI application factory exposing /health, /ready, /metrics and uniform envelopes."""

from __future__ import annotations

import time
from collections.abc import Awaitable, Callable
from typing import Any

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from backend.shared.config import BaseServiceSettings
from backend.shared.logging import configure_logging, debug_log, is_debug_enabled
from backend.shared.responses import install_exception_handlers, ok

_PROBE_PATHS = {"/health", "/ready", "/metrics"}


def create_pooled_http_client(
    *,
    timeout: float = 30.0,
    follow_redirects: bool = False,
) -> httpx.AsyncClient:
    """Create a long-lived pooled AsyncClient shared across a microservice lifespan."""
    return httpx.AsyncClient(
        timeout=timeout,
        follow_redirects=follow_redirects,
        limits=httpx.Limits(max_connections=100, max_keepalive_connections=20),
    )


def create_service_app(
    *,
    title: str,
    version: str = "1.0.0",
    readiness_check: Callable[[], Awaitable[dict[str, bool]]] | None = None,
    lifespan: Any = None,
    enable_cors: bool = False,
    settings: BaseServiceSettings | None = None,
) -> FastAPI:
    """Build a hardened FastAPI app with standard probes, metrics, and JSON error handling."""
    explicit_debug = settings.debug if settings is not None else None
    configure_logging(
        level=settings.log_level if settings is not None else "INFO",
        debug=explicit_debug,
    )
    app = FastAPI(title=title, version=version, lifespan=lifespan)
    install_exception_handlers(app)

    service_tag = (
        title.replace("Greenlight ", "")
        .split("(")[0]
        .strip()
        .replace(" ", "_")
        .upper()[:14]
        or "SERVICE"
    )

    @app.middleware("http")
    async def debug_request_observer(request: Request, call_next: Any) -> Response:
        if request.url.path in _PROBE_PATHS or not is_debug_enabled(explicit_debug):
            return await call_next(request)
        t0 = time.perf_counter()
        debug_log(
            service_tag,
            "HTTP_REQ",
            f"{request.method} {request.url.path}",
            debug=explicit_debug,
            query=str(request.url.query) if request.url.query else None,
        )
        try:
            response = await call_next(request)
        except Exception as exc:
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            debug_log(
                service_tag,
                "HTTP_ERR",
                f"{request.method} {request.url.path} raised {type(exc).__name__}",
                debug=explicit_debug,
                error=str(exc),
                elapsed_ms=elapsed_ms,
            )
            raise
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        debug_log(
            service_tag,
            "HTTP_RES",
            f"{request.method} {request.url.path}",
            debug=explicit_debug,
            status=response.status_code,
            elapsed_ms=elapsed_ms,
        )
        return response

    if enable_cors:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
            expose_headers=["X-Cache-Hit", "X-Request-ID"],
        )

    @app.get("/health", tags=["probes"])
    async def health() -> Any:
        return ok(data={"service": title, "alive": True}, message="Healthy")

    @app.get("/ready", tags=["probes"])
    async def ready() -> Any:
        if readiness_check is None:
            return ok(data={"service": title, "ready": True}, message="Ready")
        checks = await readiness_check()
        all_ok = all(checks.values())
        return ok(
            data={"service": title, "ready": all_ok, "checks": checks},
            message="Ready" if all_ok else "Dependencies not ready",
            status=200 if all_ok else 503,
        )

    @app.get("/metrics", tags=["observability"])
    async def metrics() -> Response:
        return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

    return app
