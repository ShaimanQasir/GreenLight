"""Full-mesh end-to-end integration test across M1->M2->M3->M6->M7->M8->M9->M10->M11->M12->M13."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from fakeredis import aioredis as fake_aioredis
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.agentops.main import build_agentops_app
from backend.analyst.main import build_analyst_app
from backend.critic.main import build_critic_app
from backend.gateway.main import build_gateway_app
from backend.ideation.main import build_ideation_app
from backend.orchestrator.main import build_orchestrator_app
from backend.profile.main import build_profile_app
from backend.rag.ingestion import IngestionService
from backend.rag.main import build_rag_app
from backend.rag.pgvector_store import PgVectorStore
from backend.scorer.main import build_scorer_app
from backend.scouts.schemas import RawScoutItem
from backend.shared.config import BaseServiceSettings
from backend.shared.database import Base, DatabaseManager
from backend.validators.main import build_validators_app
from backend.verdict.main import app as m11_app


@pytest.mark.asyncio
async def test_full_end_to_end_system_discover_validate_clarify_approve_whatif_challenge(
    tmp_path: Path,
) -> None:
    db = DatabaseManager("sqlite+aiosqlite:///:memory:")
    async with db.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    redis = fake_aioredis.FakeRedis(decode_responses=True)
    vs = PgVectorStore(db)

    # Seed multi-platform RAG corpus (>=3 sources across >=2 platforms)
    ing = IngestionService(db, vs)
    await ing.ingest_batch(
        source_platform="seed",
        items=[
            RawScoutItem(
                external_id="hn_1",
                platform="hackernews",
                title="K8s NetworkPolicy Debugger",
                summary="Students struggle to inspect blocked egress pods in kind",
                url="https://news.ycombinator.com/item?id=1001",
                published_at="2026-03-01",
                fetched_at=datetime.now(UTC).isoformat(),
                raw_text="Manual NetworkPolicy debugging in kind is slow and painful for students.",
                niche_hints=["devtools"],
                stage="launched",
            ),
            RawScoutItem(
                external_id="gh_2",
                platform="github",
                title="Calico Flow Inspector",
                summary="CLI visualizing K8s policy drops",
                url="https://github.com/student/calico-flow",
                published_at="2026-04-01",
                fetched_at=datetime.now(UTC).isoformat(),
                raw_text="Calico NetworkPolicy tools lack clear student dashboard visualization.",
                niche_hints=["devtools"],
                stage="launched",
            ),
            RawScoutItem(
                external_id="rd_3",
                platform="reddit",
                title="Kubernetes DevTools Pain",
                summary="Egress testing takes hours without visual trace",
                url="https://www.reddit.com/r/kubernetes/comments/xyz",
                published_at="2026-05-01",
                fetched_at=datetime.now(UTC).isoformat(),
                raw_text="Debugging Kubernetes NetworkPolicy drops takes hours for small teams.",
                niche_hints=["devtools"],
            ),
        ],
    )

    cfg = BaseServiceSettings(
        traces_dir=str(tmp_path),
        llm_mock_mode=True,
        m2_profile_url="http://profile:8000",
        m3_orchestrator_url="http://orchestrator:8000",
        m6_rag_url="http://rag:8000",
        m7_analyst_url="http://analyst:8000",
        m8_ideation_url="http://ideation:8000",
        m9_validators_url="http://validators:8000",
        m10_scorer_url="http://scorer:8000",
        m11_verdict_url="http://verdict:8000",
        m12_critic_url="http://critic:8000",
        m13_agentops_url="http://agentops:8000",
    )

    # Wire every real microservice via in-process ASGI transports!
    services: dict[str, FastAPI] = {}

    async def mesh_router(request: httpx.Request) -> httpx.Response:
        host = request.url.host or ""
        target_app = services[host]
        transport = httpx.ASGITransport(app=target_app)
        async with httpx.AsyncClient(transport=transport, base_url=f"http://{host}:8000") as c:
            return await c.request(
                request.method,
                request.url.raw_path.decode("utf-8"),
                content=request.content,
                headers=request.headers,
            )

    mesh_client = httpx.AsyncClient(transport=httpx.MockTransport(mesh_router))

    services["profile"] = build_profile_app(db=db, redis_client=redis)
    services["rag"] = build_rag_app(db=db, redis_client=redis, vector_store=vs)
    services["analyst"] = build_analyst_app(db=db)
    services["critic"] = build_critic_app(http_client=mesh_client, settings=cfg)
    services["scorer"] = build_scorer_app(settings=cfg)
    services["validators"] = build_validators_app(http_client=mesh_client, settings=cfg)
    services["ideation"] = build_ideation_app(http_client=mesh_client, settings=cfg)
    services["verdict"] = m11_app
    services["agentops"] = build_agentops_app(db=db, settings=cfg)
    services["orchestrator"] = build_orchestrator_app(
        db=db, redis_client=redis, http_client=mesh_client, settings=cfg
    )
    gw_app = build_gateway_app(redis_client=redis, http_client=mesh_client, settings=cfg)

    with (
        TestClient(services["profile"]),
        TestClient(services["rag"]),
        TestClient(services["analyst"]),
        TestClient(services["critic"]),
        TestClient(services["scorer"]),
        TestClient(services["validators"]),
        TestClient(services["ideation"]),
        TestClient(services["agentops"]),
        TestClient(services["orchestrator"]),
        TestClient(gw_app) as client,
    ):
        # Refresh M7 niches
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=services["analyst"]),
            base_url="http://analyst:8000",
        ) as ac:
            await ac.post("/refresh")

        # 1. U1 Register & authenticate via Gateway
        reg = client.post(
            "/auth/register",
            json={
                "email": "e2e@nu.edu.pk",
                "password": "supersecretpassword",
                "display_name": "Zainab Tariq",
                "skills": ["Python", "React", "Kubernetes"],
                "hours_per_week": 10,
                "weeks_available": 12,
                "team_size": 2,
                "goal": "portfolio",
                "interests": ["devtools"],
            },
        )
        assert reg.status_code == 201
        headers = {"Authorization": f"Bearer {reg.json()['data']['token']}"}

        # 2. U5 Validate missing target_user/hours -> Clarify -> Answer -> Verdict Card
        val = client.post(
            "/validate",
            headers=headers,
            json={
                "title": "K8s NetworkPolicy Debugger",
                "pitch_text": "Visualizes dropped NetworkPolicy packets in kind clusters.",
            },
        )
        assert val.status_code == 200
        v_data = val.json()["data"]
        assert v_data["status"] == "awaiting_clarification"
        run_id = v_data["run_id"]
        assert len(v_data["clarifications"]) == 2

        ans = client.post(
            f"/runs/{run_id}/answer",
            headers=headers,
            json={"answers": {"target_user": "CS DevOps students", "estimated_hours": "80"}},
        )
        assert ans.status_code == 200
        ans_data = ans.json()["data"]
        assert ans_data["status"] == "completed"
        assert ans_data["verdict"]["verdict"] in {"GO", "PIVOT"}
        idea_id = ans_data["idea_id"]

        # 3. U8 Challenge a claim (verifies Critic decision + M11 verdict recalculation)
        chal = client.post(
            f"/ideas/{idea_id}/challenge",
            headers=headers,
            json={
                "dimension": "demand_pain",
                "claim_text": "Manual NetworkPolicy debugging in kind is slow",
                "counter_hint": "takes hours",
            },
        )
        assert chal.status_code == 200
        chal_data = chal.json()["data"]
        assert chal_data["critic_decision"] in {"penalized", "defended"}
        assert chal_data["verdict"] is not None
        assert len(chal_data["verdict"]["scores"]) == 6

        # 4. U7 Apply What-If -> produces version 2
        wi = client.post(
            f"/ideas/{idea_id}/whatif",
            headers=headers,
            json={
                "target_dimension": "competition",
                "proposed_change": "Narrow specifically to CS4032 kind/Calico labs",
            },
        )
        assert wi.status_code == 200
        assert wi.json()["data"]["version"] == 2

        # 5. U9 History & versions
        vers = client.get(f"/ideas/{idea_id}/versions", headers=headers)
        assert vers.status_code == 200
        assert len(vers.json()["data"]) == 2

        # 6. U2 Discover mode
        disc = client.post(
            "/discover",
            headers=headers,
            json={"niche_wish": "devtools", "max_candidates": 2},
        )
        assert disc.status_code == 200
        assert len(disc.json()["data"]["ranked_ideas"]) >= 1
        assert len(disc.json()["data"]["dropped_by_skeptic"]) >= 1

        # 7. M13 AgenticOps traces & summary
        tr = client.get(f"/runs/{run_id}/trace", headers=headers)
        assert tr.status_code == 200
        assert len(tr.json()["data"]["steps"]) >= 3

        ops = client.get("/agentops/summary", headers=headers)
        assert ops.status_code == 200
        assert ops.json()["data"]["total_runs"] >= 1

        # 8. U4 Budget Approval Pause -> Approve & Decline flows
        orch_client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=services["orchestrator"]),
            base_url="http://orchestrator:8000",
        )
        prof_get = client.get("/profile", headers=headers).json()["data"]
        b_start = await orch_client.post(
            "/internal/validate",
            json={
                "user_id": prof_get["profile"]["user_id"],
                "profile_version_id": prof_get["profile_version_id"],
                "profile": prof_get["profile"],
                "title": "Expensive Deep Search Idea",
                "pitch_text": "Tests budget approval pause and user confirmation flow.",
                "target_user": "Students",
                "estimated_hours": 50,
                "simulate_expensive_scout": True,
            },
        )
        assert b_start.status_code == 200
        b_data = b_start.json()["data"]
        assert b_data["status"] == "awaiting_approval"
        b_run_id = b_data["run_id"]

        b_dec = client.post(
            f"/runs/{b_run_id}/approve",
            headers=headers,
            json={"approved": False, "note": "Too expensive"},
        )
        assert b_dec.status_code == 200
        assert b_dec.json()["data"]["status"] == "aborted"
        await orch_client.aclose()

    await mesh_client.aclose()
    await redis.flushall()


@pytest.mark.asyncio
async def test_orchestrator_redis_persistence_whatif_hours_and_startup_audience(
    tmp_path: Path,
) -> None:
    from backend.orchestrator.schemas import (
        StartDiscoverDTO,
        StartValidateDTO,
        SubmitAnswerDTO,
        TriggerWhatIfDTO,
    )
    from backend.orchestrator.state_machine import OrchestratorService
    from backend.profile.models import User
    from backend.profile.repositories import UserProfileRepository
    from backend.shared.schemas import ComputeTier, DimensionName, GoalType, StudentProfile

    db = DatabaseManager("sqlite+aiosqlite:///:memory:")
    async with db.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    redis = fake_aioredis.FakeRedis(decode_responses=True)
    vs = PgVectorStore(db)
    ing = IngestionService(db, vs)
    await ing.ingest_batch(
        source_platform="seed",
        items=[
            RawScoutItem(
                external_id="hn_1",
                platform="hackernews",
                title="Incident Alert Triage",
                summary="Oncall engineers waste hours triaging noisy alerts",
                url="https://news.ycombinator.com/item?id=9001",
                published_at="2026-04-01",
                fetched_at=datetime.now(UTC).isoformat(),
                raw_text="Oncall alert triage is noisy and slow across paging tools.",
                niche_hints=["devops"],
            ),
            RawScoutItem(
                external_id="gh_1",
                platform="github",
                title="Alert Triage Copilot",
                summary="Deduplicates noisy alerts cleanly",
                url="https://github.com/org/alert-triage",
                published_at="2026-04-05",
                fetched_at=datetime.now(UTC).isoformat(),
                raw_text="Deduplicates noisy Kubernetes alerts across Prometheus rules.",
                niche_hints=["devops"],
            ),
            RawScoutItem(
                external_id="rd_1",
                platform="reddit",
                title="Oncall burnout thread",
                summary="Hard to correlate deploys with paging alerts",
                url="https://www.reddit.com/r/sre/comments/abc",
                published_at="2026-04-09",
                fetched_at=datetime.now(UTC).isoformat(),
                raw_text="SRE teams complain correlated deploy alert routing is missing.",
                niche_hints=["devops"],
            ),
        ],
    )

    async with db.transaction() as sess:
        repo = UserProfileRepository()
        sess.add(
            User(
                id="u_startup",
                email="founder@startup.io",
                password_hash="h",
                display_name="Founder",
            )
        )
        await sess.flush()
        pv = await repo.create_profile_version(
            sess,
            user_id="u_startup",
            hours_per_week=20,
            weeks_available=8,
            team_size=2,
            compute_tier="paid",
            goal=GoalType.STARTUP,
            skills=["python", "kubernetes"],
            interests=["devops"],
        )

    cfg = BaseServiceSettings(
        traces_dir=str(tmp_path),
        llm_mock_mode=True,
        m2_profile_url="http://profile:8000",
        m3_orchestrator_url="http://orchestrator:8000",
        m4_scouts_url="http://scouts:8000",
        m6_rag_url="http://rag:8000",
        m7_analyst_url="http://analyst:8000",
        m8_ideation_url="http://ideation:8000",
        m9_validators_url="http://validators:8000",
        m10_scorer_url="http://scorer:8000",
        m11_verdict_url="http://verdict:8000",
        m12_critic_url="http://critic:8000",
        m13_agentops_url="http://agentops:8000",
    )

    services: dict[str, FastAPI] = {}

    async def mesh_router(request: httpx.Request) -> httpx.Response:
        host = request.url.host or ""
        if host == "scouts":
            return httpx.Response(503, json={"success": False, "message": "Scout offline"})
        target_app = services[host]
        transport = httpx.ASGITransport(app=target_app)
        async with httpx.AsyncClient(transport=transport, base_url=f"http://{host}:8000") as c:
            return await c.request(
                request.method,
                request.url.raw_path.decode("utf-8"),
                content=request.content,
                headers=request.headers,
            )

    mesh_client = httpx.AsyncClient(transport=httpx.MockTransport(mesh_router))
    services["profile"] = build_profile_app(db=db, redis_client=redis)
    services["rag"] = build_rag_app(db=db, redis_client=redis, vector_store=vs)
    services["analyst"] = build_analyst_app(db=db)
    services["critic"] = build_critic_app(http_client=mesh_client, settings=cfg)
    services["scorer"] = build_scorer_app(settings=cfg)
    services["validators"] = build_validators_app(http_client=mesh_client, settings=cfg)
    services["ideation"] = build_ideation_app(http_client=mesh_client, settings=cfg)
    services["verdict"] = m11_app
    services["agentops"] = build_agentops_app(db=db, settings=cfg)

    profile_dto = StudentProfile(
        user_id="u_startup",
        profile_version=pv.version_num,
        skills=["python", "kubernetes"],
        hours_per_week=20,
        weeks_available=8,
        team_size=2,
        compute=ComputeTier.PAID,
        goal=GoalType.STARTUP,
        interests=["devops"],
    )

    with (
        TestClient(services["profile"]),
        TestClient(services["rag"]),
        TestClient(services["analyst"]),
        TestClient(services["critic"]),
        TestClient(services["scorer"]),
        TestClient(services["validators"]),
        TestClient(services["ideation"]),
        TestClient(services["agentops"]) as ops_client,
    ):
        orch_a = OrchestratorService(
            db=db, redis_client=redis, http_client=mesh_client, settings=cfg
        )
        paused, cache_hit = await orch_a.start_validate(
            StartValidateDTO(
                user_id="u_startup",
                profile_version_id=pv.id,
                profile=profile_dto,
                title="Deploy Alert Correlator",
                pitch_text="Correlates Prometheus alert bursts with recent Kubernetes deployments.",
            )
        )
        assert cache_hit is False
        assert paused["status"] == "awaiting_clarification"
        run_id = paused["run_id"]
        idea_id = paused["idea_id"]

        # Simulate container restart / replica switch using a fresh OrchestratorService instance
        orch_b = OrchestratorService(
            db=db, redis_client=redis, http_client=mesh_client, settings=cfg
        )
        assert run_id not in orch_b._run_context
        resumed = await orch_b.submit_answers(
            run_id,
            SubmitAnswerDTO(
                user_id="u_startup",
                answers={"target_user": "SRE teams", "estimated_hours": "95"},
            ),
        )
        assert resumed["status"] == "completed"

        trace_data = ops_client.get(f"/runs/{run_id}/trace").json()["data"]
        agent_names = [s["agent"] for s in trace_data["steps"]]
        assert "m12_input_guard" in agent_names
        assert "m6_kb_retriever" in agent_names
        assert "m7_feature_extractor" in agent_names
        assert "m9_parallel_scorers" in agent_names
        assert "m11_verdict_engine" in agent_names
        assert "m2_persist_verdict" in agent_names

        # Apply What-If specifying 48h scope -> must reflect 48h (not hardcoded 75.0)
        wi = await orch_b.apply_whatif(
            idea_id,
            TriggerWhatIfDTO(
                user_id="u_startup",
                target_dimension=DimensionName.FEASIBILITY,
                proposed_change="Trim to 48 hours Kubernetes-only MVP",
            ),
        )
        assert wi["version"] == 2
        feas_score = next(s for s in wi["verdict"]["scores"] if s["dimension"] == "feasibility")
        assert feas_score["features"]["estimated_hours"] == 48.0

        # Startup Discover mode must not inject hardcoded "Students"
        disc = await orch_b.run_discover(
            StartDiscoverDTO(
                user_id="u_startup",
                profile_version_id=pv.id,
                profile=profile_dto,
                niche_wish="devops",
                max_candidates=2,
            )
        )
        assert len(disc["ranked_ideas"]) >= 1
        disc_trace = ops_client.get(f"/runs/{disc['run_id']}/trace").json()["data"]
        assert [s["agent"] for s in disc_trace["steps"]] == [
            "m7_niche_list",
            "m6_discover_search",
            "m8_ideation_debate",
        ]
        # Verify created startup Discover idea does not default target_user to "Students"
        from sqlalchemy import select as sa_select

        from backend.profile.models import IdeaVersion as IdeaVersionModel

        async with db.session() as sess:
            top_idea_id = disc["ranked_ideas"][0]["idea_id"]
            ver_row = (
                (
                    await sess.execute(
                        sa_select(IdeaVersionModel).where(IdeaVersionModel.idea_id == top_idea_id)
                    )
                )
                .scalars()
                .first()
            )
            assert ver_row is not None
            assert "students" not in ver_row.target_user.lower()

    await mesh_client.aclose()
    await redis.flushall()
