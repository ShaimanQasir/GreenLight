"""Downstream HTTP service proxy preserving {status, success, message, data} contracts."""

from __future__ import annotations

from typing import Any

import httpx

from backend.shared.config import BaseServiceSettings, get_settings
from backend.shared.logging import debug_log
from backend.shared.responses import AppError, ExternalServiceError, UnauthorizedError


class DownstreamClient:
    """Async HTTP client wrapping internal microservice calls with clean error translation."""

    def __init__(
        self,
        settings: BaseServiceSettings | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._injected_client = http_client

    async def request_external_json(
        self,
        *,
        method: str,
        url: str,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        timeout: float = 10.0,
    ) -> dict[str, Any]:
        """Execute an outbound OAuth/external JSON request reusing the pooled client."""
        try:
            if self._injected_client is not None:
                resp = await self._injected_client.request(
                    method,
                    url,
                    params=params,
                    headers=headers,
                    timeout=timeout,
                )
            else:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    resp = await client.request(
                        method,
                        url,
                        params=params,
                        headers=headers,
                    )
        except httpx.HTTPError as exc:
            raise ExternalServiceError(f"OAuth provider unreachable: {exc}") from exc

        if resp.status_code in {400, 401, 403}:
            raise UnauthorizedError("Google credential verification failed")
        if resp.status_code >= 500:
            raise ExternalServiceError("Google OAuth service returned an upstream error")
        try:
            payload = resp.json()
        except ValueError as exc:
            raise UnauthorizedError("Invalid JSON from Google OAuth verification") from exc
        if not isinstance(payload, dict):
            raise UnauthorizedError("Unexpected payload from Google OAuth verification")
        return payload

    async def request_json(
        self,
        *,
        method: str,
        url: str,
        json_body: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        timeout: float = 25.0,
    ) -> tuple[dict[str, Any], dict[str, str]]:
        dbg = self._settings.debug
        try:
            if self._injected_client is not None:
                resp = await self._injected_client.request(
                    method,
                    url,
                    json=json_body,
                    params=params,
                    timeout=timeout,
                )
            else:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    resp = await client.request(
                        method,
                        url,
                        json=json_body,
                        params=params,
                    )
        except httpx.HTTPError as exc:
            debug_log("GATEWAY", "PROXY_ERR", f"{method} {url} failed", debug=dbg, error=str(exc))
            raise ExternalServiceError(f"Downstream request failed: {exc}") from exc

        debug_log("GATEWAY", "PROXY_CALL", f"{method} {url}", debug=dbg, status=resp.status_code)

        try:
            payload = resp.json()
        except ValueError as exc:
            raise ExternalServiceError("Downstream service returned non-JSON response") from exc

        if resp.status_code >= 400 or payload.get("success") is False:
            raise AppError(
                message=str(payload.get("message", "Upstream request failed")),
                status_code=int(payload.get("status", resp.status_code)),
                data=payload.get("data", []),
            )

        fwd_headers: dict[str, str] = {}
        if "x-cache-hit" in resp.headers:
            fwd_headers["X-Cache-Hit"] = resp.headers["x-cache-hit"]
        return payload, fwd_headers
