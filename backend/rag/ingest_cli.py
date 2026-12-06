"""M6i Scheduled Ingestion CLI (pulls from M4 Scouts or seeds corpus into M6 RAG)."""

from __future__ import annotations

import argparse
import asyncio
import json
from datetime import UTC, datetime, timedelta

import httpx
import redis.asyncio as aioredis

from backend.rag.embedder import EmbeddingProvider
from backend.rag.ingestion import IngestionService
from backend.rag.pgvector_store import PgVectorStore
from backend.scouts.schemas import RawScoutItem
from backend.shared.config import get_settings
from backend.shared.database import DatabaseManager
from backend.shared.logging import debug_log
from backend.shared.redis_client import VersionedCache

_SEED_NICHES = [
    ("devtools", "Kubernetes NetworkPolicy Visual Debugger", "Inspect dropped cluster packets"),
    ("edtech", "Pytest CS Lab Rubric Grader", "Automated feedback citing test assertions"),
    ("devtools", "Zero-Config Docker Compose Profiler", "Measure container RAM/CPU limits"),
    ("privacy", "Offline IndexedDB Flashcard Sync", "Local-first study cards with sync"),
    ("aiops", "Prompt Injection Firewall Proxy", "Strip hidden HTML instructions pre-LLM"),
    ("edtech", "LaTeX Bibliography Citation Linter", "Detect missing DOIs and broken PDF refs"),
    ("fintech", "Peer Textbook Escrow Ledger", "Verified peer book exchange with ID check"),
    ("devtools", "OpenAPI Contract Drift Detector", "Fail CI when backend DTO breaks client"),
    ("aiops", "Deterministic Rubric Score Verifier", "Verify LLM scores cite KB chunks"),
    ("productivity", "Offline SQLite Query Playground", "Browser WASM SQLite sandbox for DBs"),
]


def generate_seed_corpus(count: int = 1500) -> list[RawScoutItem]:
    """Generate >=1,500 multi-platform idea cards across 4 sources for offline/dev seeding."""
    platforms = ["hackernews", "github", "reddit", "yc_directory"]
    now = datetime.now(UTC)
    items: list[RawScoutItem] = []
    for i in range(count):
        niche, base_title, base_desc = _SEED_NICHES[i % len(_SEED_NICHES)]
        variant = i // len(_SEED_NICHES)
        plat = platforms[i % len(platforms)]
        pub = (now - timedelta(days=i % 240)).date().isoformat()
        title = f"{base_title} v{variant}"
        summary = f"{base_desc} (cohort {variant}, built for {niche} teams)"
        items.append(
            RawScoutItem(
                external_id=f"{plat}_{i}",
                platform=plat,
                title=title,
                summary=summary,
                url=f"https://example.invalid/{plat}/card/{i}",
                published_at=pub,
                fetched_at=now.isoformat(),
                raw_text=f"{title}. {summary}. Users report slow manual workflows in {niche}.",
                niche_hints=[niche],
                stage="launched" if i % 3 == 0 else "seed",
            )
        )
    return items


async def _fetch_live_items(
    m4_scouts_url: str, limit_per_source: int = 30
) -> tuple[list[RawScoutItem], dict[str, str]]:
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            f"{m4_scouts_url.rstrip('/')}/scout",
            json={
                "query": "",
                "sources": ["hn", "github", "reddit", "yc", "producthunt"],
                "limit_per_source": limit_per_source,
            },
        )
        resp.raise_for_status()
        body = resp.json()["data"]
        items = [RawScoutItem(**row) for row in body.get("items", [])]
        return items, body.get("errors", {})


async def _run_ingest(mode: str, count: int, limit_per_source: int) -> None:
    cfg = get_settings()
    db = DatabaseManager(cfg.database_url)
    vs = PgVectorStore(db)
    r_client = None
    cache = None
    try:
        r_client = aioredis.from_url(cfg.redis_url, decode_responses=True)
        cache = VersionedCache(r_client)
        if not await cache.ping():
            cache = None
    except Exception:
        cache = None

    embedder = EmbeddingProvider(settings=cfg)
    svc = IngestionService(db, vs, cache=cache, embedder=embedder)
    res: dict[str, object]

    if mode in {"live", "hybrid"}:
        live_items: list[RawScoutItem] = []
        scout_errors: dict[str, str] = {}
        try:
            live_items, scout_errors = await _fetch_live_items(cfg.m4_scouts_url, limit_per_source)
        except Exception as exc:
            debug_log(
                "M6_INGEST",
                "LIVE_ERR",
                "Live scout collection failed",
                debug=cfg.debug,
                mode=mode,
                error=str(exc),
            )
            if mode == "live":
                raise
        live_res = (
            await svc.ingest_batch(source_platform="live_scouts", items=live_items)
            if live_items
            else {"fetched": 0, "added_cards": 0, "deduped": 0, "indexed_chunks": 0}
        )
        if mode == "hybrid" and not live_items:
            seed_items = generate_seed_corpus(count)
            seed_res = await svc.ingest_batch(source_platform="seed_snapshot", items=seed_items)
            res = {
                "mode": "hybrid_seed_fallback",
                "live": live_res,
                "seed": seed_res,
                "errors": scout_errors,
            }
        else:
            res = {"mode": mode, "live": live_res, "errors": scout_errors}
    else:
        items = generate_seed_corpus(count)
        res = await svc.ingest_batch(source_platform="seed_snapshot", items=items)

    print(json.dumps(res, indent=2), flush=True)
    if r_client is not None:
        await r_client.aclose()  # type: ignore[attr-defined]
    await db.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description="Greenlight M6i Ingestion Runner")
    parser.add_argument("--mode", choices=["live", "seed", "hybrid"], default="seed")
    parser.add_argument("--count", type=int, default=1500)
    parser.add_argument("--limit-per-source", type=int, default=25)
    args = parser.parse_args()
    asyncio.run(_run_ingest(args.mode, args.count, args.limit_per_source))


if __name__ == "__main__":
    main()
