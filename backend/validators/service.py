"""4 parallel validation agents mapping cleanly across all 6 versioned dimensions."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx

from backend.shared.config import BaseServiceSettings, get_settings
from backend.shared.logging import debug_log
from backend.shared.schemas import DimensionName
from backend.validators.schemas import ValidateScoresRequestDTO


class ValidationScorersService:
    """Dispatches 4 parallel agent groups to M10 Scoring Server and aggregates telemetry."""

    def __init__(
        self,
        *,
        settings: BaseServiceSettings | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._http = http_client

    async def score_all(self, dto: ValidateScoresRequestDTO) -> dict[str, Any]:
        """Run 4 parallel scorer agents (Demand, Comp+Diff, Feasibility+Learning, Risk)."""
        groups = [
            ("demand_pain_agent", [DimensionName.DEMAND_PAIN]),
            ("competition_diff_agent", [DimensionName.COMPETITION, DimensionName.DIFFERENTIATION]),
            ("student_fit_agent", [DimensionName.FEASIBILITY, DimensionName.LEARNING]),
            ("risk_agent", [DimensionName.RISK]),
        ]

        results = await asyncio.gather(
            *[self._run_agent_group(agent_name, dims, dto) for agent_name, dims in groups]
        )

        scores: list[dict[str, Any]] = []
        agent_telemetry: list[dict[str, Any]] = []
        total_cost = 0.0
        total_tokens_in = 0
        total_tokens_out = 0
        total_fallbacks = 0

        for group_scores, tele in results:
            scores.extend(group_scores)
            agent_telemetry.append(tele)
            total_cost += float(tele["cost_usd"])
            total_tokens_in += int(tele["tokens_in"])
            total_tokens_out += int(tele["tokens_out"])
            total_fallbacks += int(tele["fallbacks"])

        debug_log(
            "M9_VALIDATORS",
            "SCORE_ALL",
            "Completed 4 parallel scorer agent groups",
            debug=self._settings.debug,
            score_count=len(scores),
            tokens_in=total_tokens_in,
            tokens_out=total_tokens_out,
            fallbacks=total_fallbacks,
            cost_usd=total_cost,
        )
        return {
            "scores": scores,
            "telemetry": {
                "agents": agent_telemetry,
                "total_cost_usd": round(total_cost, 6),
                "total_tokens_in": total_tokens_in,
                "total_tokens_out": total_tokens_out,
                "fallbacks": total_fallbacks,
            },
        }

    async def _run_agent_group(
        self,
        agent_name: str,
        dims: list[DimensionName],
        dto: ValidateScoresRequestDTO,
    ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        group_scores: list[dict[str, Any]] = []
        cost = 0.0
        tin = 0
        tout = 0
        fallbacks = 0

        for dim in dims:
            payload = {
                "dimension": dim.value,
                "idea_text": dto.idea_text,
                "profile": dto.profile.model_dump(mode="json"),
                "evidence": [e.model_dump(mode="json") for e in dto.evidence],
                "features": dto.features,
            }
            res = await self._call_m10(payload)
            group_scores.append(res["dimension_score"])
            cost += float(res.get("cost_usd", 0.0))
            tin += int(res.get("tokens_in", 0))
            tout += int(res.get("tokens_out", 0))
            if res.get("fallback_used"):
                fallbacks += 1

        return group_scores, {
            "agent": agent_name,
            "dimensions": [d.value for d in dims],
            "cost_usd": round(cost, 6),
            "tokens_in": tin,
            "tokens_out": tout,
            "fallbacks": fallbacks,
        }

    async def _call_m10(self, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self._settings.m10_scorer_url.rstrip('/')}/score"
        last_exc: Exception | None = None
        for attempt in range(2):
            try:
                if self._http is not None:
                    resp = await self._http.post(url, json=payload, timeout=240.0)
                else:
                    async with httpx.AsyncClient(timeout=240.0) as client:
                        resp = await client.post(url, json=payload)
                resp.raise_for_status()
                return resp.json()["data"]
            except (httpx.TimeoutException, httpx.HTTPStatusError) as exc:
                last_exc = exc
                status = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else 504
                if attempt == 0 and status >= 500:
                    await asyncio.sleep(0.35)
                    continue
                raise
        assert last_exc is not None
        raise last_exc
