"""Tests for atomic DB transactions, versioned Redis caching, rate limits, and LLM fallback."""

from __future__ import annotations

import httpx
import pytest
from fakeredis import aioredis as fake_aioredis
from sqlalchemy import Integer, String, select
from sqlalchemy.orm import Mapped, mapped_column

from backend.shared.config import BaseServiceSettings
from backend.shared.database import Base, DatabaseManager
from backend.shared.llm_client import HostedLLMClient, LLMCallResult
from backend.shared.logging import debug_log
from backend.shared.redis_client import (
    SlidingWindowRateLimiter,
    VersionedCache,
    build_kb_cache_key,
    build_verdict_cache_key,
)


class _SampleRow(Base):
    __tablename__ = "shared_test_rows"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)


@pytest.mark.asyncio
async def test_database_transaction_commits_and_rolls_back_atomically() -> None:
    db = DatabaseManager("sqlite+aiosqlite:///:memory:")
    async with db.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Atomic commit with two writes
    async with db.transaction() as sess:
        sess.add(_SampleRow(name="first"))
        sess.add(_SampleRow(name="second"))

    async with db.session() as sess:
        rows = (await sess.execute(select(_SampleRow))).scalars().all()
        assert len(rows) == 2

    # Atomic rollback if second write fails
    with pytest.raises(RuntimeError, match="forced failure"):
        async with db.transaction() as sess:
            sess.add(_SampleRow(name="should_rollback"))
            await sess.flush()
            raise RuntimeError("forced failure")

    async with db.session() as sess:
        rows_after = (await sess.execute(select(_SampleRow))).scalars().all()
        assert [r.name for r in rows_after] == ["first", "second"]

    await db.dispose()


@pytest.mark.asyncio
async def test_versioned_cache_keys_and_hits() -> None:
    redis = fake_aioredis.FakeRedis(decode_responses=True)
    cache = VersionedCache(redis)

    k1 = build_verdict_cache_key(
        idea_text="AI Lab Grader",
        profile_version=1,
        rubric_bundle_version="r1",
        engine_version="v1",
    )
    k2 = build_verdict_cache_key(
        idea_text="AI Lab Grader",
        profile_version=2,
        rubric_bundle_version="r1",
        engine_version="v1",
    )
    k3 = build_verdict_cache_key(
        idea_text="AI Lab Grader",
        profile_version=1,
        rubric_bundle_version="r2",
        engine_version="v1",
    )
    assert len({k1, k2, k3}) == 3

    kb_k = build_kb_cache_key(query="grader", filters={"source": "hn"})
    assert kb_k.startswith("kb:search:")

    miss_val, hit1 = await cache.get_json(k1)
    assert miss_val is None and hit1 is False

    await cache.set_json(k1, {"verdict": "GO", "score": 73.5}, ttl_seconds=60)
    hit_val, hit2 = await cache.get_json(k1)
    assert hit2 is True
    assert hit_val == {"verdict": "GO", "score": 73.5}

    await redis.flushall()


@pytest.mark.asyncio
async def test_sliding_window_rate_limiter_enforces_and_slides() -> None:
    redis = fake_aioredis.FakeRedis(decode_responses=True)
    limiter = SlidingWindowRateLimiter(redis)

    d1 = await limiter.check(scope="gw", identifier="u1", limit=2, window_seconds=10, now_ms=10_000)
    d2 = await limiter.check(scope="gw", identifier="u1", limit=2, window_seconds=10, now_ms=12_000)
    d3 = await limiter.check(scope="gw", identifier="u1", limit=2, window_seconds=10, now_ms=15_000)

    assert d1.allowed is True and d1.remaining == 1
    assert d2.allowed is True and d2.remaining == 0
    assert d3.allowed is False and d3.retry_after_seconds >= 1

    # Slide past 10_000 + 10_000 = 20_000ms so the first request expires cleanly
    d4 = await limiter.check(scope="gw", identifier="u1", limit=2, window_seconds=10, now_ms=20_001)
    assert d4.allowed is True and d4.remaining == 0

    await redis.flushall()


@pytest.mark.asyncio
async def test_llm_client_gemini_primary_then_grok_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = BaseServiceSettings(
        gemini_api_key="fake-gem",
        grok_api_key="fake-grok",
        llm_mock_mode=False,
    )
    client = HostedLLMClient(settings)

    async def fail_gemini(*_args, **_kwargs) -> LLMCallResult:
        raise RuntimeError("Gemini quota exceeded")

    async def ok_grok(*_args, **_kwargs) -> LLMCallResult:
        return LLMCallResult(
            text='{"score": 4.0}',
            model="llama-3.3-70b-versatile",
            provider="grok_openai_compat",
            tokens_in=10,
            tokens_out=5,
            cost_usd=0.0001,
            latency_ms=42.0,
        )

    monkeypatch.setattr(client, "_call_gemini", fail_gemini)
    monkeypatch.setattr(client, "_call_openai_compat", ok_grok)

    res = await client.generate(system_prompt="s", user_prompt="u")
    assert res.provider == "grok_openai_compat"
    assert res.text == '{"score": 4.0}'


@pytest.mark.asyncio
async def test_debug_log_flag_formatting_and_secret_redaction(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DEBUG", "false")
    debug_log("orchestrator", "guard", "Hidden when disabled", run_id="r1")
    assert capsys.readouterr().out == ""

    debug_log(
        "orchestrator",
        "guard",
        "Visible when debug true",
        debug=True,
        run_id="r1",
        api_key="super-secret-value",
        latency_ms=12.345,
    )
    out = capsys.readouterr().out
    assert "[DEBUG]" in out
    assert "[ORCHESTRATOR  ]" in out
    assert "[GUARD             ]" in out
    assert "Visible when debug true" in out
    assert "api_key=***" in out
    assert "super-secret-value" not in out
    assert "latency_ms=12.35" in out


@pytest.mark.asyncio
async def test_llm_client_reuses_injected_pooled_http_client() -> None:
    calls = 0

    async def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(
            200,
            json={
                "candidates": [{"content": {"parts": [{"text": '{"score": 4.2}'}]}}],
                "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 5},
            },
        )

    pooled = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    settings = BaseServiceSettings(
        gemini_api_key="test-key",
        llm_mock_mode=False,
        debug=False,
    )
    client = HostedLLMClient(settings, http_client=pooled)

    res1 = await client.generate(system_prompt="s", user_prompt="u")
    res2 = await client.generate(system_prompt="s", user_prompt="u")
    assert calls == 2
    assert res1.provider == "gemini" and res2.provider == "gemini"
    assert not pooled.is_closed
    await pooled.aclose()


@pytest.mark.asyncio
async def test_llm_client_routes_through_m5_relay_when_enabled() -> None:
    seen_urls: list[str] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        return httpx.Response(
            200,
            json={
                "candidates": [{"content": {"parts": [{"text": '{"score": 3.8}'}]}}],
                "usageMetadata": {"promptTokenCount": 8, "candidatesTokenCount": 4},
            },
        )

    pooled = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    settings = BaseServiceSettings(
        gemini_api_key="test-key",
        m5_tools_url="http://tools:8000",
        llm_via_m5_proxy=True,
        llm_mock_mode=False,
    )
    client = HostedLLMClient(settings, http_client=pooled)

    res = await client.generate(system_prompt="s", user_prompt="u")
    assert res.provider == "gemini"
    assert seen_urls == ["http://tools:8000/llm-relay"]
    await pooled.aclose()
