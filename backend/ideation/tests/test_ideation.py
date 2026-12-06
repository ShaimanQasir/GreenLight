"""Tests for M8 Ideator + Gap Analyst + Skeptic bounded debate & M12 Critic integration."""

from __future__ import annotations

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.critic.main import build_critic_app
from backend.ideation.main import build_ideation_app
from backend.shared.config import BaseServiceSettings
from backend.shared.schemas import ComputeTier, EvidenceItem, GoalType, StudentProfile


@pytest.mark.asyncio
async def test_m8_debate_drops_defeated_ideas_and_evaluates_challenges() -> None:
    m12_app = build_critic_app()
    m12_transport = httpx.ASGITransport(app=m12_app)

    async def bridge(request: httpx.Request) -> httpx.Response:
        async with httpx.AsyncClient(transport=m12_transport, base_url="http://critic:8000") as c:
            return await c.request(
                request.method,
                request.url.raw_path.decode("utf-8"),
                content=request.content,
                headers=request.headers,
            )

    m8_http = httpx.AsyncClient(transport=httpx.MockTransport(bridge))
    m8_app = build_ideation_app(
        settings=BaseServiceSettings(m12_critic_url="http://critic:8000", llm_mock_mode=True),
        http_client=m8_http,
    )

    profile = StudentProfile(
        user_id="u_1",
        skills=["python", "react"],
        hours_per_week=10,
        weeks_available=12,
        team_size=1,
        compute=ComputeTier.LAPTOP,
        goal=GoalType.PORTFOLIO,
        interests=["devtools"],
    )
    ev_pool = [
        EvidenceItem(
            evidence_id="card_1#c0",
            card_id="card_1",
            quote="Manual DevTools workflows are infeasible for solo students when 400h needed.",
            source="hackernews",
            url="https://news.ycombinator.com/item?id=1",
            retrieved_at="2026-11-10",
        ),
        EvidenceItem(
            evidence_id="card_2#c0",
            card_id="card_2",
            quote="Existing CI tools ignore slow local tests in Python repos.",
            source="github",
            url="https://github.com/org/repo",
            retrieved_at="2026-11-10",
        ),
    ]

    with TestClient(m12_app), TestClient(m8_app) as client:
        res = client.post(
            "/debate",
            json={
                "profile": profile.model_dump(mode="json"),
                "niche_wish": "devtools",
                "evidence_pool": [e.model_dump(mode="json") for e in ev_pool],
                "max_rounds": 3,
            },
        )
        assert res.status_code == 200
        data = res.json()["data"]
        assert len(data["dropped"]) == 1
        assert "Wrapper Clone" in data["dropped"][0]["title"]
        assert len(data["survivors"]) == 2
        assert data["rounds_executed"] <= 3

        chal = client.post(
            "/challenge",
            json={
                "claim_id": "claim_1",
                "dimension": "demand_pain",
                "claim_text": "Existing CI tools ignore slow local tests",
                "counter_hint": "slow local tests",
                "evidence_pool": [e.model_dump(mode="json") for e in ev_pool],
            },
        )
        assert chal.status_code == 200
        assert chal.json()["data"]["critic_decision"] == "penalized"
        assert chal.json()["data"]["score_delta"] == -0.5

    await m8_http.aclose()
