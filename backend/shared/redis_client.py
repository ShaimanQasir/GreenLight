"""Redis sliding-window rate limiter, versioned cache, and SSE Pub/Sub helpers."""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from dataclasses import dataclass
from typing import Any

import redis.asyncio as aioredis
from redis.exceptions import ResponseError

SLIDING_WINDOW_LUA = """
local key = KEYS[1]
local now_ms = tonumber(ARGV[1])
local window_ms = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local member = ARGV[4]

local window_start = now_ms - window_ms
redis.call('ZREMRANGEBYSCORE', key, '-inf', window_start)
local current = redis.call('ZCARD', key)

if current < limit then
    redis.call('ZADD', key, now_ms, member)
    redis.call('PEXPIRE', key, window_ms)
    return {1, limit - current - 1, now_ms + window_ms, 0}
else
    local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
    local reset_ms = now_ms + window_ms
    if oldest[2] then
        reset_ms = tonumber(oldest[2]) + window_ms
    end
    local retry_sec = math.max(1, math.ceil((reset_ms - now_ms) / 1000))
    return {0, 0, reset_ms, retry_sec}
end
"""


@dataclass(frozen=True)
class RateLimitDecision:
    """Result of a sliding-window rate-limit check."""

    allowed: bool
    limit: int
    remaining: int
    reset_epoch_ms: int
    retry_after_seconds: int


class SlidingWindowRateLimiter:
    """Atomic Redis Sorted-Set (ZSET) sliding-window log rate limiter."""

    def __init__(self, redis_client: aioredis.Redis) -> None:
        self._redis = redis_client
        self._script = self._redis.register_script(SLIDING_WINDOW_LUA)

    async def check(
        self,
        *,
        scope: str,
        identifier: str,
        limit: int,
        window_seconds: int = 60,
        now_ms: int | None = None,
    ) -> RateLimitDecision:
        key = f"rl:{scope}:{identifier}"
        ts_ms = int(time.time() * 1000) if now_ms is None else now_ms
        window_ms = window_seconds * 1000
        member = f"{ts_ms}:{uuid.uuid4().hex}"
        try:
            allowed, remaining, reset_ms, retry_sec = await self._script(
                keys=[key],
                args=[ts_ms, window_ms, limit, member],
            )
        except ResponseError as exc:
            # Fallback for lightweight mock Redis clients without Lua support
            if "unknown command" not in str(exc).lower() and "eval" not in str(exc).lower():
                raise
            allowed, remaining, reset_ms, retry_sec = await self._fallback_zset_check(
                key=key,
                now_ms=ts_ms,
                window_ms=window_ms,
                limit=limit,
                member=member,
            )
        return RateLimitDecision(
            allowed=bool(allowed),
            limit=limit,
            remaining=int(remaining),
            reset_epoch_ms=int(reset_ms),
            retry_after_seconds=int(retry_sec),
        )

    async def _fallback_zset_check(
        self,
        *,
        key: str,
        now_ms: int,
        window_ms: int,
        limit: int,
        member: str,
    ) -> tuple[int, int, int, int]:
        window_start = now_ms - window_ms
        await self._redis.zremrangebyscore(key, "-inf", window_start)
        current = int(await self._redis.zcard(key))
        if current < limit:
            await self._redis.zadd(key, {member: now_ms})
            await self._redis.pexpire(key, window_ms)
            return 1, limit - current - 1, now_ms + window_ms, 0
        oldest = await self._redis.zrange(key, 0, 0, withscores=True)
        reset_ms = int(oldest[0][1]) + window_ms if oldest else now_ms + window_ms
        retry_sec = max(1, (reset_ms - now_ms + 999) // 1000)
        return 0, 0, reset_ms, retry_sec


class VersionedCache:
    """Redis JSON cache with explicit hit visibility and versioned cache keys."""

    def __init__(self, redis_client: aioredis.Redis) -> None:
        self._redis = redis_client

    async def get_json(self, key: str) -> tuple[Any | None, bool]:
        raw = await self._redis.get(key)
        if raw is None:
            return None, False
        return json.loads(raw), True

    async def set_json(self, key: str, value: Any, ttl_seconds: int = 3600) -> None:
        serialized = json.dumps(value, default=str)
        await self._redis.set(key, serialized, ex=ttl_seconds)

    async def delete(self, key: str) -> None:
        await self._redis.delete(key)

    async def ping(self) -> bool:
        try:
            return bool(await self._redis.ping())
        except Exception:
            return False

    async def get_kb_snapshot_version(self) -> str:
        """Return active Knowledge Base snapshot version (defaults to 'v1')."""
        val = await self._redis.get("kb:snapshot:version")
        if val is None:
            return "v1"
        text = str(val).strip()
        if not text:
            return "v1"
        return text if text.startswith("v") else f"v{text}"

    async def bump_kb_snapshot_version(self) -> str:
        """Atomically advance KB snapshot version so stale search/verdict caches expire."""
        cur = await self._redis.get("kb:snapshot:version")
        if cur is None:
            # Start from 1 -> bump to 2 on first ingestion change
            await self._redis.set("kb:snapshot:version", "1")
        new_num = int(await self._redis.incr("kb:snapshot:version"))
        return f"v{new_num}"

    async def record_kb_cache_event(self, *, hit: bool) -> None:
        """Increment Redis KB cache hit or miss telemetry counters."""
        key = "kb:stats:hits" if hit else "kb:stats:misses"
        await self._redis.incr(key)

    async def get_kb_cache_stats(self) -> dict[str, Any]:
        """Return live KB cache hits, misses, and hit_rate percentage."""
        hits = int(await self._redis.get("kb:stats:hits") or 0)
        misses = int(await self._redis.get("kb:stats:misses") or 0)
        total = hits + misses
        return {
            "hits": hits,
            "misses": misses,
            "hit_rate": round(hits / total, 4) if total > 0 else 0.0,
        }


def stable_hash(payload: Any) -> str:
    """Compute deterministic SHA-256 hex digest for cache-key components."""
    encoded = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()[:16]


def build_verdict_cache_key(
    *,
    idea_text: str,
    profile_version: int,
    rubric_bundle_version: str,
    engine_version: str,
    kb_snapshot_version: str = "v1",
) -> str:
    """Build version-aware verdict cache key preventing stale hits after profile/rule edits."""
    idea_sig = stable_hash(idea_text.strip().lower())
    return (
        f"verdict:{idea_sig}:pv{profile_version}:rb{rubric_bundle_version}"
        f":eng{engine_version}:kb{kb_snapshot_version}"
    )


def build_kb_cache_key(
    *,
    query: str,
    filters: dict[str, Any],
    kb_snapshot_version: str = "v1",
) -> str:
    """Build versioned KB search cache key."""
    q_sig = stable_hash(query.strip().lower())
    f_sig = stable_hash(filters)
    return f"kb:search:{q_sig}:{f_sig}:kb{kb_snapshot_version}"
