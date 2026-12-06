"""Sliding-window rate-limiting dependencies configured from config/budgets.yaml."""

from __future__ import annotations

from collections.abc import Callable, Coroutine
from pathlib import Path
from typing import Any

from fastapi import Request, Response

from backend.shared.config import get_settings, load_yaml_file
from backend.shared.redis_client import SlidingWindowRateLimiter
from backend.shared.responses import RateLimitError


def _load_limits() -> dict[str, int]:
    settings = get_settings()
    cfg_path = Path(settings.config_dir) / "budgets.yaml"
    if not cfg_path.exists():
        return {"auth_per_minute": 15, "standard_per_minute": 60, "heavy_workflow_per_minute": 10}
    raw = load_yaml_file(str(cfg_path))
    rl = raw.get("rate_limits", {})
    return {
        "auth_per_minute": int(rl.get("auth_per_minute", 15)),
        "standard_per_minute": int(rl.get("standard_per_minute", 60)),
        "heavy_workflow_per_minute": int(rl.get("heavy_workflow_per_minute", 10)),
    }


def rate_limit_tier(tier: str) -> Callable[[Request, Response], Coroutine[Any, Any, None]]:
    """Return a FastAPI dependency enforcing sliding-window rate limits per IP/user."""

    async def _dependency(request: Request, response: Response) -> None:
        limiter: SlidingWindowRateLimiter | None = getattr(
            request.app.state, "rate_limiter", None
        )
        if limiter is None:
            return
        limits = _load_limits()
        max_req = limits.get(tier, 60)
        client_host = request.client.host if request.client else "unknown"
        auth_header = request.headers.get("authorization", "")
        ident = f"{client_host}:{hash(auth_header) & 0xFFFF}" if auth_header else client_host

        decision = await limiter.check(
            scope=f"gw:{tier}",
            identifier=ident,
            limit=max_req,
            window_seconds=60,
        )
        response.headers["X-RateLimit-Limit"] = str(decision.limit)
        response.headers["X-RateLimit-Remaining"] = str(decision.remaining)
        response.headers["X-RateLimit-Reset"] = str(decision.reset_epoch_ms)
        if not decision.allowed:
            raise RateLimitError(
                f"Sliding-window rate limit exceeded for tier '{tier}'",
                retry_after=decision.retry_after_seconds,
            )

    return _dependency
