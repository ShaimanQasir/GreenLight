"""Integration tests for M2 Profile, 3NF DB Transactions, Ideas, Verdicts & Redis Cache."""

from __future__ import annotations

import pytest
from fakeredis import aioredis as fake_aioredis
from fastapi.testclient import TestClient

from backend.profile.main import build_profile_app
from backend.profile.models import Card, CardChunk, CardSource
from backend.profile.seed_cli import DEMO_ACCOUNTS, seed_demo_users
from backend.shared.database import Base, DatabaseManager
from backend.shared.schemas import (
    ComputeTier,
    DimensionName,
    DimensionScore,
    GoalType,
    StudentProfile,
)
from backend.verdict.engine import DeterministicVerdictEngine
from backend.verdict.schemas import EvidenceGateMeta, VerdictRequest


@pytest.mark.asyncio
async def test_m2_end_to_end_transactions_versioning_and_cache() -> None:
    db = DatabaseManager("sqlite+aiosqlite:///:memory:")
    async with db.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Seed one KB card + chunk to verify foreign key link on dimension_score_evidences
    async with db.transaction() as sess:
        sess.add(
            Card(
                id="card_8f21",
                canonical_name="ExampleApp",
                summary="Test product",
                cleaned_text="Test product cleaned text",
                dedupe_fingerprint="fp_8f21",
            )
        )
        sess.add(
            CardSource(
                id="src_1",
                card_id="card_8f21",
                platform="hackernews",
                external_id="hn_1",
                url="https://news.ycombinator.com/item?id=1",
            )
        )
        sess.add(
            CardChunk(
                id="card_8f21#c2",
                card_id="card_8f21",
                card_source_id="src_1",
                chunk_index=2,
                chunk_text="Export takes 40 seconds on large files.",
            )
        )

    redis = fake_aioredis.FakeRedis(decode_responses=True)
    app = build_profile_app(db=db, redis_client=redis)

    with TestClient(app) as client:
        # 1. Register user + initial v1 profile atomically
        reg = client.post(
            "/internal/auth/register",
            json={
                "email": "student@nu.edu.pk",
                "password": "strongpassword123",
                "display_name": "Ali Khan",
                "skills": ["Python", "React"],
                "hours_per_week": 10,
                "weeks_available": 12,
                "team_size": 2,
                "compute": "laptop",
                "goal": "portfolio",
                "interests": ["devtools", "edtech"],
            },
        )
        assert reg.status_code == 201
        user_id = reg.json()["data"]["user"]["id"]
        assert reg.json()["data"]["profile"]["profile_version"] == 1

        # Duplicate email rejected cleanly with 409
        dup = client.post(
            "/internal/auth/register",
            json={
                "email": "student@nu.edu.pk",
                "password": "strongpassword123",
                "display_name": "Ali",
            },
        )
        assert dup.status_code == 409
        assert dup.json()["success"] is False

        # 2. Verify credentials
        bad_pw = client.post(
            "/internal/auth/verify",
            json={"email": "student@nu.edu.pk", "password": "wrong"},
        )
        assert bad_pw.status_code == 401

        good_pw = client.post(
            "/internal/auth/verify",
            json={"email": "student@nu.edu.pk", "password": "strongpassword123"},
        )
        assert good_pw.status_code == 200
        assert good_pw.json()["data"]["profile"]["skills"] == ["Python", "React"]

        # 3. Create Idea A (v1) + compute & persist deterministic verdict
        idea_res = client.post(
            "/internal/ideas",
            json={
                "user_id": user_id,
                "title": "CS Lab Rubric Assistant",
                "origin": "own",
                "pitch_text": "Automated rubric grader for Python and C++ labs.",
                "target_user": "CS TAs",
                "problem_statement": "Manual lab grading takes 10 hours weekly.",
            },
        )
        assert idea_res.status_code == 201
        idea_id = idea_res.json()["data"]["idea_id"]
        ver1_id = idea_res.json()["data"]["version_id"]

        profile_obj = StudentProfile(
            user_id=user_id,
            profile_version=1,
            skills=["Python", "React"],
            hours_per_week=10,
            weeks_available=12,
            team_size=2,
            compute=ComputeTier.LAPTOP,
            goal=GoalType.PORTFOLIO,
            interests=["devtools"],
        )
        scores = [
            DimensionScore(
                dimension=d,
                score=4.0 if d != DimensionName.COMPETITION else 2.0,
                confidence=0.8,
                evidence_ids=["card_8f21#c2"],
                reason=f"Cited evidence for {d.value}",
                rubric_version=f"{d.value}@v1",
                model="test",
            )
            for d in DimensionName
        ]
        vr = DeterministicVerdictEngine().evaluate(
            VerdictRequest(
                idea_id=idea_id,
                version=1,
                run_id="run_m2_1",
                profile=profile_obj,
                scores=scores,
                evidence_meta=EvidenceGateMeta(n_sources=5, n_platforms=2, estimated_hours=90),
            )
        )

        persist = client.post(
            "/internal/verdicts",
            json={
                "user_id": user_id,
                "profile_version": 1,
                "idea_version_id": ver1_id,
                "idea_text": "Automated rubric grader for Python and C++ labs.",
                "verdict_result": vr.model_dump(mode="json"),
            },
        )
        assert persist.status_code == 201

        # 4. Cache hit visible for profile_version=1, cache miss after profile update (v2)
        c_hit = client.get(
            "/internal/verdicts/cache",
            params={
                "idea_text": "Automated rubric grader for Python and C++ labs.",
                "profile_version": 1,
            },
        )
        assert c_hit.status_code == 200
        assert c_hit.headers["X-Cache-Hit"] == "true"
        assert c_hit.json()["data"]["cache_hit"] is True

        upd = client.put(
            f"/internal/profiles/{user_id}",
            json={
                "skills": ["Python", "Docker", "Kubernetes"],
                "hours_per_week": 15,
                "weeks_available": 12,
                "team_size": 2,
                "compute": "free_gpu",
                "goal": "startup",
                "interests": ["devops"],
            },
        )
        assert upd.status_code == 200
        assert upd.json()["data"]["profile"]["profile_version"] == 2

        c_miss = client.get(
            "/internal/verdicts/cache",
            params={
                "idea_text": "Automated rubric grader for Python and C++ labs.",
                "profile_version": 2,
            },
        )
        assert c_miss.headers["X-Cache-Hit"] == "false"
        assert c_miss.json()["data"]["cache_hit"] is False

        # 5. Fork v2 of Idea A + Create Idea B + Compare
        fork_res = client.post(
            f"/internal/ideas/{idea_id}/versions",
            json={
                "user_id": user_id,
                "pitch_text": "Narrowed CS Lab Grader strictly to pytest suites.",
                "applied_whatif_change": "Narrow segment to raise Competition",
            },
        )
        assert fork_res.status_code == 201
        assert fork_res.json()["data"]["version_num"] == 2

        idea_b = client.post(
            "/internal/ideas",
            json={
                "user_id": user_id,
                "title": "K8s NetworkPolicy Visualizer",
                "origin": "generated",
                "pitch_text": "Interactive visualizer for kind/Calico NetworkPolicy drops.",
            },
        )
        idea_b_id = idea_b.json()["data"]["idea_id"]

        listed = client.get("/internal/ideas", params={"user_id": user_id})
        assert len(listed.json()["data"]) == 2

        vers = client.get(f"/internal/ideas/{idea_id}/versions", params={"user_id": user_id})
        assert len(vers.json()["data"]) == 2

        cmp_res = client.get(
            "/internal/compare",
            params={"user_id": user_id, "idea_a": idea_id, "idea_b": idea_b_id},
        )
        assert cmp_res.status_code == 200
        assert cmp_res.json()["data"]["idea_a"]["idea_id"] == idea_id
        assert cmp_res.json()["data"]["idea_b"]["idea_id"] == idea_b_id

    await redis.flushall()


@pytest.mark.asyncio
async def test_seed_demo_users_is_idempotent_and_login_ready() -> None:
    db = DatabaseManager("sqlite+aiosqlite:///:memory:")
    async with db.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    first = await seed_demo_users(db)
    assert len(first["created"]) == len(DEMO_ACCOUNTS)
    assert first["existing"] == []

    second = await seed_demo_users(db)
    assert second["created"] == []
    assert len(second["existing"]) == len(DEMO_ACCOUNTS)

    app = build_profile_app(db=db, redis_client=fake_aioredis.FakeRedis(decode_responses=True))
    with TestClient(app) as client:
        for acct in DEMO_ACCOUNTS:
            v_res = client.post(
                "/internal/auth/verify",
                json={"email": acct.email, "password": acct.password},
            )
            assert v_res.status_code == 200
            assert v_res.json()["data"]["user"]["email"] == acct.email
            assert v_res.json()["data"]["profile"]["goal"] == acct.goal.value
