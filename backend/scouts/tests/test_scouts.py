"""Tests for M4 Scouts routing strictly through M5 Tool Layer with failure isolation."""

from __future__ import annotations

import httpx
import pytest
from fakeredis import aioredis as fake_aioredis
from fastapi.testclient import TestClient

from backend.scouts.main import build_scouts_app
from backend.shared.config import BaseServiceSettings
from backend.tools.main import build_tools_app


@pytest.mark.asyncio
async def test_scouts_route_through_m5_and_handle_partial_source_failure() -> None:
    async def upstream_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "hacker-news.firebaseio.com/v0/showstories.json" in url:
            return httpx.Response(200, json=[101])
        if "hacker-news.firebaseio.com/v0/item/101.json" in url:
            return httpx.Response(
                200,
                json={
                    "id": 101,
                    "title": "Show HN: Local K8s Debugger",
                    "text": "Helps debug NetworkPolicy rules.",
                    "time": 1700000000,
                    "url": "https://github.com/example/k8s-dbg",
                },
            )
        if "api.github.com/search/repositories" in url:
            assert request.headers.get("authorization") == "Bearer gh_test_token"
            return httpx.Response(
                200,
                json={
                    "items": [
                        {
                            "id": 999,
                            "full_name": "student/k8s-dbg",
                            "description": "K8s Policy Visualizer",
                            "html_url": "https://github.com/student/k8s-dbg",
                            "topics": ["kubernetes", "devtools"],
                            "created_at": "2026-03-01T00:00:00Z",
                        }
                    ]
                },
            )
        if "reddit.com" in url:
            # Simulate transient 503 failure on Reddit while HN + GitHub succeed
            return httpx.Response(503, text="Reddit temporarily unavailable")
        if "api.ycombinator.com/v0.1/companies" in url:
            return httpx.Response(
                200,
                json={
                    "companies": [
                        {
                            "id": "yc_42",
                            "name": "NetPolicy Studio",
                            "oneLiner": "Visual k8s network policy builder",
                            "url": "https://www.ycombinator.com/companies/netpolicy-studio",
                            "tags": ["devtools", "kubernetes"],
                            "status": "Active",
                        }
                    ]
                },
            )
        if "api.producthunt.com/v2/api/graphql" in url:
            assert request.method == "POST"
            assert request.headers.get("authorization") == "Bearer ph_test_token"
            return httpx.Response(
                200,
                json={
                    "data": {
                        "posts": {
                            "edges": [
                                {
                                    "node": {
                                        "id": "ph_77",
                                        "name": "K8sGuard",
                                        "tagline": "Audit k8s policies visually",
                                        "description": "Checks cluster NetworkPolicy drops",
                                        "url": "https://www.producthunt.com/posts/k8sguard",
                                        "createdAt": "2026-04-02T10:00:00Z",
                                        "topics": {
                                            "edges": [{"node": {"name": "Developer Tools"}}]
                                        },
                                    }
                                }
                            ]
                        }
                    }
                },
            )
        return httpx.Response(404, text="Unknown")

    redis = fake_aioredis.FakeRedis(decode_responses=True)
    m5_upstream = httpx.AsyncClient(transport=httpx.MockTransport(upstream_handler))
    m5_app = build_tools_app(redis_client=redis, http_client=m5_upstream)
    m5_transport = httpx.ASGITransport(app=m5_app)

    async def m5_bridge(request: httpx.Request) -> httpx.Response:
        async with httpx.AsyncClient(transport=m5_transport, base_url="http://tools:8000") as c:
            return await c.request(
                request.method,
                request.url.raw_path.decode("utf-8"),
                content=request.content,
                headers=request.headers,
            )

    scouts_http = httpx.AsyncClient(transport=httpx.MockTransport(m5_bridge))
    scouts_app = build_scouts_app(
        http_client=scouts_http,
        settings=BaseServiceSettings(
            m5_tools_url="http://tools:8000",
            github_token="gh_test_token",
            producthunt_token="ph_test_token",
        ),
    )

    with TestClient(m5_app), TestClient(scouts_app) as client:
        res = client.post(
            "/scout",
            json={
                "query": "k8s",
                "sources": ["hn", "github", "reddit", "yc", "producthunt"],
                "limit_per_source": 5,
            },
        )
        assert res.status_code == 200
        body = res.json()
        assert body["success"] is True
        data = body["data"]
        assert data["counts"]["hn"] == 1
        assert data["counts"]["github"] == 1
        assert data["counts"]["reddit"] == 0
        assert data["counts"]["yc"] == 1
        assert data["counts"]["producthunt"] == 1
        assert "reddit" in data["errors"]
        assert data["total_fetched"] == 4

        bad = client.post("/scout", json={"sources": ["unknown_site"]})
        assert bad.status_code == 400
        assert bad.json()["success"] is False

    await scouts_http.aclose()
    await m5_upstream.aclose()
    await redis.flushall()


@pytest.mark.asyncio
async def test_hackernews_concurrent_fetch_isolates_item_errors() -> None:
    async def upstream_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "showstories.json" in url:
            return httpx.Response(200, json=[1, 2, 3, 4])
        if "/item/2.json" in url:
            return httpx.Response(503, text="HN item error")
        story_id = url.rsplit("/", 1)[-1].replace(".json", "")
        return httpx.Response(
            200,
            json={
                "id": int(story_id),
                "title": f"Show HN: Tool {story_id}",
                "text": "Helps inspect k8s clusters",
                "time": 1700000000,
                "url": f"https://example.com/{story_id}",
            },
        )

    redis = fake_aioredis.FakeRedis(decode_responses=True)
    m5_upstream = httpx.AsyncClient(transport=httpx.MockTransport(upstream_handler))
    m5_app = build_tools_app(redis_client=redis, http_client=m5_upstream)
    m5_transport = httpx.ASGITransport(app=m5_app)

    async def m5_bridge(request: httpx.Request) -> httpx.Response:
        async with httpx.AsyncClient(transport=m5_transport, base_url="http://tools:8000") as c:
            return await c.request(
                request.method,
                request.url.raw_path.decode("utf-8"),
                content=request.content,
                headers=request.headers,
            )

    scouts_http = httpx.AsyncClient(transport=httpx.MockTransport(m5_bridge))
    scouts_app = build_scouts_app(
        http_client=scouts_http,
        settings=BaseServiceSettings(m5_tools_url="http://tools:8000"),
    )

    with TestClient(m5_app), TestClient(scouts_app) as client:
        res = client.post(
            "/scout",
            json={"query": "k8s", "sources": ["hn"], "limit_per_source": 4},
        )
        assert res.status_code == 200
        items = res.json()["data"]["items"]
        assert [it["external_id"] for it in items] == ["hn_1", "hn_3", "hn_4"]

    await scouts_http.aclose()
    await m5_upstream.aclose()
    await redis.flushall()


@pytest.mark.asyncio
async def test_producthunt_soft_skips_when_unconfigured_and_yc_paginates() -> None:
    async def upstream_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "api.ycombinator.com/v0.1/companies?page=1" in url:
            return httpx.Response(
                200,
                json={
                    "nextPage": "https://api.ycombinator.com/v0.1/companies?page=2",
                    "companies": [
                        {
                            "id": "yc_p1",
                            "name": "StackTrace One",
                            "oneLiner": "Page 1 observability tool",
                            "url": "https://www.ycombinator.com/companies/stacktrace-one",
                            "tags": ["devtools"],
                        }
                    ],
                },
            )
        if "api.ycombinator.com/v0.1/companies?page=2" in url:
            return httpx.Response(
                200,
                json={
                    "companies": [
                        {
                            "id": "yc_p2",
                            "name": "TracePage Two",
                            "oneLiner": "Page 2 profiler tool",
                            "url": "https://www.ycombinator.com/companies/tracepage-two",
                            "tags": ["devtools"],
                        }
                    ],
                },
            )
        return httpx.Response(404)

    redis = fake_aioredis.FakeRedis(decode_responses=True)
    m5_upstream = httpx.AsyncClient(transport=httpx.MockTransport(upstream_handler))
    m5_app = build_tools_app(redis_client=redis, http_client=m5_upstream)
    m5_transport = httpx.ASGITransport(app=m5_app)

    async def m5_bridge(request: httpx.Request) -> httpx.Response:
        async with httpx.AsyncClient(transport=m5_transport, base_url="http://tools:8000") as c:
            return await c.request(
                request.method,
                request.url.raw_path.decode("utf-8"),
                content=request.content,
                headers=request.headers,
            )

    scouts_http = httpx.AsyncClient(transport=httpx.MockTransport(m5_bridge))
    scouts_app = build_scouts_app(
        http_client=scouts_http,
        settings=BaseServiceSettings(m5_tools_url="http://tools:8000", producthunt_token=""),
    )

    with TestClient(m5_app), TestClient(scouts_app) as client:
        res = client.post(
            "/scout",
            json={"query": "tool", "sources": ["yc", "producthunt"], "limit_per_source": 3},
        )
        assert res.status_code == 200
        data = res.json()["data"]
        assert data["counts"]["producthunt"] == 0
        assert "producthunt" not in data["errors"]
        assert data["counts"]["yc"] == 2
        assert {it["external_id"] for it in data["items"]} == {"yc_yc_p1", "yc_yc_p2"}

    await scouts_http.aclose()
    await m5_upstream.aclose()
    await redis.flushall()
