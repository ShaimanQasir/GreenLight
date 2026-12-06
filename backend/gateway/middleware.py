"""Gateway authentication middleware enforcing valid Access JWTs on non-public routes."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from backend.gateway.auth import TokenService
from backend.shared.responses import AppError, fail

_PUBLIC_EXACT_ROUTES: dict[str, set[str]] = {
    "GET": {"/health", "/ready", "/metrics", "/docs", "/openapi.json", "/redoc"},
    "POST": {"/auth/register", "/auth/login", "/auth/google", "/auth/refresh"},
}


def is_public_route(method: str, path: str) -> bool:
    """Return True only for CORS preflight, probes, docs, and unauthenticated auth endpoints."""
    normalized_method = method.upper()
    if normalized_method == "OPTIONS":
        return True
    allowed = _PUBLIC_EXACT_ROUTES.get(normalized_method)
    return allowed is not None and path in allowed


class GatewayAuthMiddleware(BaseHTTPMiddleware):
    """Reject unauthenticated, malformed, expired, refresh, or blacklisted tokens centrally."""

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        if is_public_route(request.method, request.url.path):
            return await call_next(request)

        auth_header = request.headers.get("authorization", "")
        if not auth_header.lower().startswith("bearer "):
            return fail(message="Missing Bearer access token", status=401)

        raw_token = auth_header[7:].strip()
        if not raw_token:
            return fail(message="Missing Bearer access token", status=401)

        token_service: TokenService | None = getattr(request.app.state, "token_service", None)
        if token_service is None:
            return fail(message="Authentication service unavailable", status=503)

        try:
            request.state.user = await token_service.verify_access_token(raw_token)
        except AppError as exc:
            return fail(message=exc.message, status=exc.status_code, data=exc.data)

        return await call_next(request)
