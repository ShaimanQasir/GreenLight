"""Tests for M10 Scoring Server: schema validation, invalid JSON retry + fallback, abstention."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.scorer.main import build_scorer_app
from backend.shared.config import BaseServiceSettings
from backend.shared.schemas import ComputeTier, EvidenceItem, GoalType, StudentProfile


def test_scorer_abstains_without_evidence_and_recovers_from_invalid_json() -> None:
    app = build_scorer_app(settings=BaseServiceSettings(llm_mock_mode=True))
    profile = StudentProfile(
        user_id="u_1",
        skills=["python", "react"],
        hours_per_week=10,
        weeks_available=12,
        team_size=2,
        compute=ComputeTier.LAPTOP,
        goal=GoalType.PORTFOLIO,
    )
    ev = EvidenceItem(
        evidence_id="card_8f21#c2",
        card_id="card_8f21",
        quote="Export is slow on large datasets.",
        source="hackernews",
        url="https://news.ycombinator.com/item?id=1",
        retrieved_at="2026-11-10",
    )

    with TestClient(app) as client:
        # 1. Abstain when evidence is empty for demand_pain
        r_abs = client.post(
            "/score",
            json={
                "dimension": "demand_pain",
                "idea_text": "Fast exporter",
                "profile": profile.model_dump(mode="json"),
                "evidence": [],
            },
        )
        assert r_abs.status_code == 200
        assert r_abs.json()["data"]["dimension_score"]["abstained"] is True

        # 2. Invalid JSON triggers retry + fallback to hosted LLM chain cleanly
        r_fb = client.post(
            "/score",
            json={
                "dimension": "demand_pain",
                "idea_text": "Fast CSV exporter for students",
                "profile": profile.model_dump(mode="json"),
                "evidence": [ev.model_dump(mode="json")],
                "features": {"n_sources": 4, "complaint_count": 3},
                "force_local_raw_response": "{invalid json !!!",
            },
        )
        assert r_fb.status_code == 200
        data = r_fb.json()["data"]
        assert data["fallback_used"] is True
        assert data["retries"] == 1
        assert data["dimension_score"]["evidence_ids"] == ["card_8f21#c2"]
        assert 0.0 <= data["dimension_score"]["score"] <= 5.0
