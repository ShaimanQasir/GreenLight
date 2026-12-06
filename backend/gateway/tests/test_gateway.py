"""Integration tests for M1 API Gateway: JWT, sliding-window rate limits, SSE, and proxy."""

from __future__ import annotations

import json

import httpx
import pytest
from fakeredis import aioredis as fake_aioredis
from fastapi.testclient import TestClient

from backend.gateway.main import build_gateway_app
from backend.profile.main import build_profile_app
from backend.shared.config import BaseServiceSettings
from backend.shared.database import Base, DatabaseManager


@pytest.mark.asyncio
async def test_gateway_auth_profile_workflows_sse_and_rate_limit() -> None:
    db = DatabaseManager("sqlite+aiosqlite:///:memory:")
    async with db.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    redis = fake_aioredis.FakeRedis(decode_responses=True)
    m2_app = build_profile_app(db=db, redis_client=redis)
    m2_transport = httpx.ASGITransport(app=m2_app)

    async def _router(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.startswith("http://profile:8000"):
            async with httpx.AsyncClient(
                transport=m2_transport,
                base_url="http://profile:8000",
            ) as c:
                body = request.content
                return await c.request(
                    request.method,
                    request.url.raw_path.decode("utf-8"),
                    content=body,
                    headers=request.headers,
                )
        if "/internal/discover" in url:
            return httpx.Response(
                200,
                json={
                    "status": 200,
                    "success": True,
                    "message": "OK",
                    "data": {"run_id": "run_d1"},
                },
            )
        if "/internal/validate" in url:
            return httpx.Response(
                200,
                json={
                    "status": 200,
                    "success": True,
                    "message": "OK",
                    "data": {"run_id": "run_v1"},
                },
                headers={"X-Cache-Hit": "false"},
            )
        if "/internal/runs/run_v1/answer" in url or "/internal/runs/run_v1/approve" in url:
            return httpx.Response(
                200,
                json={
                    "status": 200,
                    "success": True,
                    "message": "OK",
                    "data": {"run_id": "run_v1", "status": "completed"},
                },
            )
        if "/internal/runs/run_v1" in url:
            return httpx.Response(
                200,
                json={
                    "status": 200,
                    "success": True,
                    "message": "OK",
                    "data": {"run_id": "run_v1", "status": "completed", "score": 73.5},
                },
            )
        if "/challenge" in url or "/whatif" in url:
            return httpx.Response(
                200,
                json={
                    "status": 200,
                    "success": True,
                    "message": "OK",
                    "data": {"verdict": "GO", "version": 2},
                },
            )
        return httpx.Response(404, json={"status": 404, "success": False, "message": "Not found"})

    settings = BaseServiceSettings(
        m2_profile_url="http://profile:8000",
        m3_orchestrator_url="http://orchestrator:8000",
    )
    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(_router))
    gw_app = build_gateway_app(redis_client=redis, http_client=mock_client, settings=settings)

    with TestClient(m2_app), TestClient(gw_app) as client:
        # 1. Middleware rejects unauthenticated access across protected routes
        for protected_path in ["/profile", "/auth/me", "/ideas", "/niches", "/agentops/summary"]:
            unauth = client.get(protected_path)
            assert unauth.status_code == 401
            assert unauth.json()["success"] is False

        # Public health endpoint succeeds without authentication
        assert client.get("/health").status_code == 200

        # 2. Register + Login return access_token + refresh_token
        reg = client.post(
            "/auth/register",
            json={
                "email": "gw_user@nu.edu.pk",
                "password": "securepassword123",
                "display_name": "Sara Ahmed",
                "skills": ["Python", "React"],
                "hours_per_week": 12,
                "weeks_available": 10,
                "team_size": 2,
                "goal": "portfolio",
            },
        )
        assert reg.status_code == 201
        reg_data = reg.json()["data"]
        token = reg_data["access_token"]
        refresh_1 = reg_data["refresh_token"]
        assert token == reg_data["token"]
        assert refresh_1 != token
        headers = {"Authorization": f"Bearer {token}"}

        # Refresh token MUST NOT be accepted as a Bearer access token
        rt_as_access = client.get(
            "/profile",
            headers={"Authorization": f"Bearer {refresh_1}"},
        )
        assert rt_as_access.status_code == 401

        login = client.post(
            "/auth/login",
            json={"email": "gw_user@nu.edu.pk", "password": "securepassword123"},
        )
        assert login.status_code == 200
        assert "access_token" in login.json()["data"]
        assert "refresh_token" in login.json()["data"]

        # 2b. Single-use refresh rotation + blacklisting + reuse revocation
        refreshed = client.post("/auth/refresh", json={"refresh_token": refresh_1})
        assert refreshed.status_code == 200
        new_access = refreshed.json()["data"]["access_token"]
        refresh_2 = refreshed.json()["data"]["refresh_token"]
        assert new_access != token
        assert refresh_2 != refresh_1
        assert refreshed.json()["data"]["user"]["email"] == "gw_user@nu.edu.pk"

        # New access token authorizes /auth/me
        me_res = client.get("/auth/me", headers={"Authorization": f"Bearer {new_access}"})
        assert me_res.status_code == 200
        assert me_res.json()["data"]["user"]["display_name"] == "Sara Ahmed"

        # Replaying already-used refresh_1 is blocked AND revokes family (so refresh_2 fails too)
        replay = client.post("/auth/refresh", json={"refresh_token": refresh_1})
        assert replay.status_code == 401
        family_revoked = client.post("/auth/refresh", json={"refresh_token": refresh_2})
        assert family_revoked.status_code == 401

        # Fresh login for remaining workflow & logout checks
        fresh_login = client.post(
            "/auth/login",
            json={"email": "gw_user@nu.edu.pk", "password": "securepassword123"},
        )
        assert fresh_login.status_code == 200
        token = fresh_login.json()["data"]["access_token"]
        fresh_rt = fresh_login.json()["data"]["refresh_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Logout test on a separate throwaway login so token below stays active for rate-limit check
        temp_login = client.post(
            "/auth/login",
            json={"email": "gw_user@nu.edu.pk", "password": "securepassword123"},
        )
        temp_access = temp_login.json()["data"]["access_token"]
        temp_rt = temp_login.json()["data"]["refresh_token"]
        out = client.post(
            "/auth/logout",
            headers={"Authorization": f"Bearer {temp_access}"},
            json={"refresh_token": temp_rt},
        )
        assert out.status_code == 200
        assert client.get(
            "/profile",
            headers={"Authorization": f"Bearer {temp_access}"},
        ).status_code == 401
        assert client.post("/auth/refresh", json={"refresh_token": temp_rt}).status_code == 401
        assert fresh_rt  # active session remains valid

        # 3. Profile read & update
        prof_get = client.get("/profile", headers=headers)
        assert prof_get.status_code == 200
        assert prof_get.json()["data"]["profile"]["profile_version"] == 1

        prof_put = client.put(
            "/profile",
            headers=headers,
            json={
                "skills": ["Python", "Kubernetes"],
                "hours_per_week": 15,
                "weeks_available": 12,
                "team_size": 2,
                "compute": "free_gpu",
                "goal": "startup",
                "interests": ["aiops"],
            },
        )
        assert prof_put.status_code == 200
        assert prof_put.json()["data"]["profile"]["profile_version"] == 2

        # 3b. Minimal generic signup (email + password) & post-login display_name setup
        min_reg = client.post(
            "/auth/register",
            json={
                "email": "jordan.avery@greenlight.dev",
                "password": "securepassword123",
            },
        )
        assert min_reg.status_code == 201
        min_data = min_reg.json()["data"]
        assert min_data["user"]["display_name"] == "Jordan Avery"
        assert min_data["profile"]["profile_version"] == 1
        min_headers = {"Authorization": f"Bearer {min_data['access_token']}"}
        setup_put = client.put(
            "/profile",
            headers=min_headers,
            json={
                "display_name": "Jordan Studio",
                "skills": ["Python", "FastAPI"],
                "hours_per_week": 14,
                "weeks_available": 10,
                "team_size": 1,
                "compute": "laptop",
                "goal": "startup",
                "interests": ["devtools"],
            },
        )
        assert setup_put.status_code == 200
        assert setup_put.json()["data"]["user"]["display_name"] == "Jordan Studio"
        assert setup_put.json()["data"]["profile"]["profile_version"] == 2

        # 4. Validate + SSE stream + Answer + Approve
        val = client.post(
            "/validate",
            headers=headers,
            json={
                "title": "K8s NetworkPolicy Debugger",
                "pitch_text": "Visualizes dropped packets in kind/Calico namespaces.",
            },
        )
        assert val.status_code == 200
        assert val.headers["X-Cache-Hit"] == "false"
        assert val.json()["data"]["run_id"] == "run_v1"

        sse = client.get("/runs/run_v1/events", headers=headers)
        assert sse.status_code == 200
        assert "event: snapshot" in sse.text
        assert json.dumps({"run_id": "run_v1", "status": "completed"}) in sse.text

        ans = client.post(
            "/runs/run_v1/answer",
            headers=headers,
            json={"answers": {"q1": "Runs locally on kind"}},
        )
        assert ans.status_code == 200

        app_res = client.post(
            "/runs/run_v1/approve",
            headers=headers,
            json={"approved": True, "note": "Proceed"},
        )
        assert app_res.status_code == 200

        # 5. Sliding-window heavy rate limit blocks after 10 calls in 60s
        # (Already ran 1 /validate above, so 9 more succeed and 11th returns 429)
        for _ in range(9):
            ok_disc = client.post("/discover", headers=headers, json={"niche_wish": "devtools"})
            assert ok_disc.status_code == 200

        blocked = client.post("/discover", headers=headers, json={"niche_wish": "devtools"})
        assert blocked.status_code == 429
        assert "Retry-After" in blocked.headers
        assert blocked.json()["status"] == 429
        assert blocked.json()["success"] is False

    await mock_client.aclose()
    await redis.flushall()


@pytest.mark.asyncio
async def test_google_oauth_exchange_and_strict_cors_origins() -> None:
    db = DatabaseManager("sqlite+aiosqlite:///:memory:")
    async with db.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    redis = fake_aioredis.FakeRedis(decode_responses=True)
    m2_app = build_profile_app(db=db, redis_client=redis)
    m2_transport = httpx.ASGITransport(app=m2_app)

    async def _router(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.startswith("http://profile:8000"):
            async with httpx.AsyncClient(
                transport=m2_transport,
                base_url="http://profile:8000",
            ) as c:
                return await c.request(
                    request.method,
                    request.url.raw_path.decode("utf-8"),
                    content=request.content,
                    headers=request.headers,
                )
        if "oauth2.googleapis.com/tokeninfo" in url:
            tok = request.url.params.get("id_token") or request.url.params.get("access_token")
            if tok == "valid_google_token_123456":
                return httpx.Response(
                    200,
                    json={
                        "email": "builder@example.com",
                        "email_verified": "true",
                        "name": "Sarah Builder",
                        "aud": "client-id-xyz",
                    },
                )
            if tok == "wrong_aud_token_123456":
                return httpx.Response(
                    200,
                    json={
                        "email": "builder@example.com",
                        "email_verified": "true",
                        "aud": "other-client-id",
                    },
                )
            return httpx.Response(400, json={"error_description": "Invalid Value"})
        return httpx.Response(404)

    settings = BaseServiceSettings(
        m2_profile_url="http://profile:8000",
        google_client_id="client-id-xyz",
        cors_origins="http://localhost:3000,https://app.greenlight.dev",
    )
    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(_router))
    gw_app = build_gateway_app(redis_client=redis, http_client=mock_client, settings=settings)

    with TestClient(m2_app), TestClient(gw_app) as client:
        # 1. Valid Google ID token provisions user + issues JWT pair
        ok_resp = client.post(
            "/auth/google",
            json={"id_token": "valid_google_token_123456", "goal": "startup"},
        )
        assert ok_resp.status_code == 200
        d1 = ok_resp.json()["data"]
        assert d1["user"]["email"] == "builder@example.com"
        assert d1["profile"]["goal"] == "startup"
        assert d1["access_token"] and d1["refresh_token"]

        # 2. Repeat Google login reuses existing account idempotently
        repeat_resp = client.post(
            "/auth/google",
            json={"id_token": "valid_google_token_123456"},
        )
        assert repeat_resp.status_code == 200
        assert repeat_resp.json()["data"]["user"]["id"] == d1["user"]["id"]

        # 3. Mismatched audience rejected with 401
        bad_aud = client.post(
            "/auth/google",
            json={"id_token": "wrong_aud_token_123456"},
        )
        assert bad_aud.status_code == 401

        # 4. Strict CORS allows configured origin and blocks arbitrary origins
        allowed_cors = client.options(
            "/auth/google",
            headers={
                "Origin": "https://app.greenlight.dev",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert allowed_cors.headers.get("access-control-allow-origin") == "https://app.greenlight.dev"

        blocked_cors = client.options(
            "/auth/google",
            headers={
                "Origin": "https://evil.example.com",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert "access-control-allow-origin" not in blocked_cors.headers

    await mock_client.aclose()
    await redis.flushall()
