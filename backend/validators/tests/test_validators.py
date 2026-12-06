"""Tests for M9 4x parallel validation scorers dispatching through M10."""

from __future__ import annotations

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.scorer.main import build_scorer_app
from backend.shared.config import BaseServiceSettings
from backend.shared.schemas import ComputeTier, EvidenceItem, GoalType, StudentProfile
from backend.validators.main import build_validators_app


@pytest.mark.asyncio
async def test_four_parallel_scorers_return_all_six_dimensions() -> None:
    m10_app = build_scorer_app(settings=BaseServiceSettings(llm_mock_mode=True))
    m10_transport = httpx.ASGITransport(app=m10_app)

    async def bridge(request: httpx.Request) -> httpx.Response:
        async with httpx.AsyncClient(transport=m10_transport, base_url="http://scorer:8000") as c:
            return await c.request(
                request.method,
                request.url.raw_path.decode("utf-8"),
                content=request.content,
                headers=request.headers,
            )

    m9_http = httpx.AsyncClient(transport=httpx.MockTransport(bridge))
    m9_app = build_validators_app(
        http_client=m9_http,
        settings=BaseServiceSettings(m10_scorer_url="http://scorer:8000"),
    )

    profile = StudentProfile(
        user_id="u_1",
        skills=["python", "react"],
        hours_per_week=10,
        weeks_available=12,
        team_size=2,
        compute=ComputeTier.LAPTOP,
        goal=GoalType.PORTFOLIO,
    )
    evidence = [
        EvidenceItem(
            evidence_id="card_1#c0",
            card_id="card_1",
            quote="Manual grading takes too long and lacks pytest citations.",
            source="hackernews",
            url="https://news.ycombinator.com/item?id=1",
            retrieved_at="2026-11-10",
        ),
        EvidenceItem(
            evidence_id="card_2#c0",
            card_id="card_2",
            quote="Students need fast rubric checks on GitHub pull requests.",
            source="github",
            url="https://github.com/org/repo",
            retrieved_at="2026-11-10",
        ),
    ]

    with TestClient(m10_app), TestClient(m9_app) as client:
        res = client.post(
            "/validate-scores",
            json={
                "idea_text": "Pytest-cited CS lab grading assistant",
                "profile": profile.model_dump(mode="json"),
                "evidence": [e.model_dump(mode="json") for e in evidence],
                "features": {"n_sources": 4, "complaint_count": 3, "estimated_hours": 80},
            },
        )
        assert res.status_code == 200
        data = res.json()["data"]
        dims = {s["dimension"] for s in data["scores"]}
        assert dims == {
            "demand_pain",
            "competition",
            "differentiation",
            "feasibility",
            "risk",
            "learning",
        }
        assert len(data["telemetry"]["agents"]) == 4

    await m9_http.aclose()
