"""Hosted LLM chain: 1st Google Gemini -> 2nd Groq/Grok OpenAI-compatible fallback."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

import httpx

from backend.shared.config import BaseServiceSettings
from backend.shared.logging import debug_log


@dataclass(frozen=True)
class LLMCallResult:
    """Unified telemetry + output envelope from any LLM provider call."""

    text: str
    model: str
    provider: str
    tokens_in: int
    tokens_out: int
    cost_usd: float
    latency_ms: float


_SAFE_GEMINI_FALLBACK_MODEL = "gemini-3.5-flash-lite"
_LLM_RELAY_HOSTS = frozenset({"generativelanguage.googleapis.com", "api.groq.com"})


def _clean_json_text(text: str, *, json_mode: bool) -> str:
    """Strip optional markdown code fences when JSON output is requested."""
    raw = text.strip()
    if json_mode and raw.startswith("```"):
        lines = raw.splitlines()
        if len(lines) >= 3 and lines[-1].strip().startswith("```"):
            raw = "\n".join(lines[1:-1]).strip()
    return raw


class HostedLLMClient:
    """Calls Gemini first and falls back to Groq/xAI Grok on failure or missing key."""

    def __init__(
        self,
        settings: BaseServiceSettings,
        *,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings
        self._http = http_client

    async def _post_json(
        self,
        url: str,
        *,
        json_body: dict[str, Any],
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        target_url = url
        payload_body = json_body
        req_headers = headers
        host = (urlparse(url).hostname or "").lower()
        if self._settings.llm_via_m5_proxy and host in _LLM_RELAY_HOSTS:
            target_url = f"{self._settings.m5_tools_url.rstrip('/')}/llm-relay"
            payload_body = {
                "url": url,
                "headers": dict(headers or {}),
                "json_body": json_body,
            }
            req_headers = None

        if self._http is not None:
            resp = await self._http.post(
                target_url,
                json=payload_body,
                headers=req_headers,
                timeout=25.0,
            )
            resp.raise_for_status()
            return resp.json()
        async with httpx.AsyncClient(timeout=25.0) as client:
            resp = await client.post(target_url, json=payload_body, headers=req_headers)
            resp.raise_for_status()
            return resp.json()

    async def generate(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        json_mode: bool = True,
        temperature: float = 0.1,
        mock_payload: dict[str, Any] | str | None = None,
    ) -> LLMCallResult:
        dbg = self._settings.debug
        if self._settings.llm_mock_mode and mock_payload is not None:
            content = json.dumps(mock_payload) if isinstance(mock_payload, dict) else mock_payload
            res = LLMCallResult(
                text=content,
                model="mock-deterministic",
                provider="mock",
                tokens_in=max(1, len(user_prompt) // 4),
                tokens_out=max(1, len(content) // 4),
                cost_usd=0.0,
                latency_ms=1.0,
            )
            debug_log(
                "LLM_CLIENT",
                "MOCK",
                "Served deterministic mock LLM response",
                debug=dbg,
                tokens_in=res.tokens_in,
                tokens_out=res.tokens_out,
            )
            return res

        errors: list[str] = []

        if self._settings.gemini_api_key:
            try:
                res = await self._call_gemini(system_prompt, user_prompt, json_mode, temperature)
                debug_log(
                    "LLM_CLIENT",
                    "GEMINI",
                    "Completed hosted LLM call",
                    debug=dbg,
                    model=res.model,
                    latency_ms=res.latency_ms,
                    tokens_in=res.tokens_in,
                    tokens_out=res.tokens_out,
                    cost_usd=res.cost_usd,
                )
                return res
            except Exception as exc:
                errors.append(f"gemini: {exc}")
                debug_log(
                    "LLM_CLIENT",
                    "GEMINI_FAIL",
                    "Gemini call failed; falling back",
                    debug=dbg,
                    error=str(exc),
                )

        if self._settings.grok_api_key:
            try:
                res = await self._call_openai_compat(
                    system_prompt,
                    user_prompt,
                    json_mode,
                    temperature,
                )
                debug_log(
                    "LLM_CLIENT",
                    "GROK",
                    "Completed fallback LLM call",
                    debug=dbg,
                    model=res.model,
                    latency_ms=res.latency_ms,
                    tokens_in=res.tokens_in,
                    tokens_out=res.tokens_out,
                )
                return res
            except Exception as exc:
                errors.append(f"grok_fallback: {exc}")
                debug_log(
                    "LLM_CLIENT",
                    "GROK_FAIL",
                    "Fallback LLM call failed",
                    debug=dbg,
                    error=str(exc),
                )

        if mock_payload is not None:
            content = json.dumps(mock_payload) if isinstance(mock_payload, dict) else mock_payload
            res = LLMCallResult(
                text=content,
                model="offline-fallback",
                provider="offline",
                tokens_in=max(1, len(user_prompt) // 4),
                tokens_out=max(1, len(content) // 4),
                cost_usd=0.0,
                latency_ms=1.0,
            )
            debug_log("LLM_CLIENT", "OFFLINE", "Served offline fallback LLM payload", debug=dbg)
            return res

        detail = "; ".join(errors or ["no keys configured"])
        raise RuntimeError(f"No hosted LLM provider succeeded: {detail}")

    async def _call_gemini(
        self,
        system_prompt: str,
        user_prompt: str,
        json_mode: bool,
        temperature: float,
    ) -> LLMCallResult:
        t0 = time.perf_counter()
        models_to_try = [self._settings.gemini_model]
        if self._settings.gemini_model != _SAFE_GEMINI_FALLBACK_MODEL:
            models_to_try.append(_SAFE_GEMINI_FALLBACK_MODEL)

        gen_cfg: dict[str, Any] = {"temperature": temperature}
        if json_mode:
            gen_cfg["responseMimeType"] = "application/json"

        body = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": gen_cfg,
        }
        payload: dict[str, Any] | None = None
        active_model = self._settings.gemini_model
        headers = {"x-goog-api-key": self._settings.gemini_api_key}
        for idx, model_name in enumerate(models_to_try):
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model_name}:generateContent"
            )
            try:
                payload = await self._post_json(url, json_body=body, headers=headers)
                active_model = model_name
                break
            except httpx.HTTPStatusError as exc:
                if idx + 1 < len(models_to_try) and exc.response.status_code in {404, 429, 503}:
                    continue
                raise

        assert payload is not None
        text = _clean_json_text(
            payload["candidates"][0]["content"]["parts"][0]["text"],
            json_mode=json_mode,
        )
        usage = payload.get("usageMetadata", {})
        tin = int(usage.get("promptTokenCount", 0))
        tout = int(usage.get("candidatesTokenCount", 0))
        cost = round((tin * 0.0000001) + (tout * 0.0000004), 6)
        return LLMCallResult(
            text=text,
            model=active_model,
            provider="gemini",
            tokens_in=tin,
            tokens_out=tout,
            cost_usd=cost,
            latency_ms=round((time.perf_counter() - t0) * 1000, 2),
        )

    async def _call_openai_compat(
        self,
        system_prompt: str,
        user_prompt: str,
        json_mode: bool,
        temperature: float,
    ) -> LLMCallResult:
        t0 = time.perf_counter()
        base = self._settings.grok_base_url.rstrip("/")
        url = f"{base}/chat/completions"
        body: dict[str, Any] = {
            "model": self._settings.grok_model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}

        headers = {"Authorization": f"Bearer {self._settings.grok_api_key}"}
        payload = await self._post_json(url, json_body=body, headers=headers)

        text = _clean_json_text(
            payload["choices"][0]["message"]["content"],
            json_mode=json_mode,
        )
        usage = payload.get("usage", {})
        tin = int(usage.get("prompt_tokens", 0))
        tout = int(usage.get("completion_tokens", 0))
        cost = round((tin * 0.00000059) + (tout * 0.00000079), 6)
        return LLMCallResult(
            text=text,
            model=self._settings.grok_model,
            provider="grok_openai_compat",
            tokens_in=tin,
            tokens_out=tout,
            cost_usd=cost,
            latency_ms=round((time.perf_counter() - t0) * 1000, 2),
        )
