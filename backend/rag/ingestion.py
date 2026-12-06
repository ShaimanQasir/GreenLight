"""Idempotent M6i ingestion pipeline: sanitize, dedupe, chunk, embed & bump snapshot."""

from __future__ import annotations

import hashlib
import re
import uuid
from datetime import UTC, datetime
from typing import Any

from prometheus_client import Counter
from sqlalchemy import func, select

from backend.profile.models import (
    Card,
    CardChunk,
    CardNiche,
    CardSource,
    IngestionRun,
    Niche,
)
from backend.rag.embedder import EmbeddingProvider, chunk_text
from backend.rag.pgvector_store import PgVectorStore
from backend.scouts.schemas import RawScoutItem
from backend.shared.database import DatabaseManager
from backend.shared.logging import debug_log
from backend.shared.redis_client import VersionedCache
from backend.shared.sanitizer import sanitize_untrusted_text

M6_INGEST_CARDS_TOTAL = Counter(
    "m6_ingest_cards_total",
    "Total cards processed during KB ingestion",
    ["outcome"],
)
M6_INGEST_BLOCKED_INJECTIONS = Counter(
    "m6_ingest_blocked_injections_total",
    "Total injection attempts sanitized during KB ingestion",
)


def _normalize_fingerprint(title: str, summary: str) -> str:
    clean_name = re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()
    clean_sum = re.sub(r"[^a-z0-9]+", " ", summary.lower()).strip()[:120]
    raw = f"{clean_name}::{clean_sum}".encode()
    return hashlib.sha256(raw).hexdigest()[:48]


def _card_id_from_fp(fp: str) -> str:
    return f"card_{fp[:8]}"


class IngestionService:
    """Repeatable, sanitized M6i pipeline writing 3NF KB tables, pgvector embeddings & snapshots."""

    def __init__(
        self,
        db: DatabaseManager,
        vector_store: PgVectorStore | None = None,
        cache: VersionedCache | None = None,
        embedder: EmbeddingProvider | None = None,
    ) -> None:
        self._db = db
        self._vectors = vector_store or PgVectorStore(db)
        self._cache = cache
        self._embedder = embedder or EmbeddingProvider()

    async def ingest_batch(
        self,
        *,
        source_platform: str,
        items: list[RawScoutItem],
    ) -> dict[str, Any]:
        await self._vectors.ensure_index()

        run_id = str(uuid.uuid4())
        added = 0
        deduped = 0
        indexed_chunks = 0
        blocked_injections = 0

        # Sanitize all external inputs before fingerprinting/chunking (defense-in-depth RAG hygiene)
        sanitized_items: list[tuple[RawScoutItem, str, str, str, int, str]] = []
        for item in items:
            s_title = sanitize_untrusted_text(item.title)
            s_summary = sanitize_untrusted_text(item.summary)
            s_raw = sanitize_untrusted_text(item.raw_text)
            item_blocked = (
                s_title.injections_blocked
                + s_summary.injections_blocked
                + s_raw.injections_blocked
            )
            blocked_injections += item_blocked
            clean_title = s_title.clean_text or item.title[:200]
            clean_sum = s_summary.clean_text or clean_title
            clean_raw = s_raw.clean_text or clean_sum
            fp = _normalize_fingerprint(clean_title, clean_sum)
            sanitized_items.append((item, clean_title, clean_sum, clean_raw, item_blocked, fp))

        async with self._db.transaction() as sess:
            run = IngestionRun(
                id=run_id,
                source_platform=source_platform,
                status="running",
                fetched_count=len(items),
                blocked_injection_count=blocked_injections,
            )
            sess.add(run)
            await sess.flush()

            batch_urls = {it.url for it, *_ in sanitized_items if it.url}
            batch_fps = {fp for *_rest, fp in sanitized_items}
            batch_slugs = {
                slug
                for it, *_ in sanitized_items
                for tag in it.niche_hints[:5]
                if (slug := re.sub(r"[^a-z0-9_-]+", "-", tag.lower()).strip("-"))
            }

            existing_urls: set[str] = set()
            if batch_urls:
                existing_urls = set(
                    (
                        await sess.execute(
                            select(CardSource.url).where(CardSource.url.in_(batch_urls))
                        )
                    )
                    .scalars()
                    .all()
                )

            cards_by_fp: dict[str, Card] = {}
            if batch_fps:
                existing_cards = (
                    await sess.execute(select(Card).where(Card.dedupe_fingerprint.in_(batch_fps)))
                ).scalars().all()
                cards_by_fp = {c.dedupe_fingerprint: c for c in existing_cards}

            niches_by_slug: dict[str, Niche] = {}
            if batch_slugs:
                existing_niches = (
                    await sess.execute(select(Niche).where(Niche.slug.in_(batch_slugs)))
                ).scalars().all()
                niches_by_slug = {n.slug: n for n in existing_niches}

            existing_card_ids = [c.id for c in cards_by_fp.values()]
            existing_links: set[tuple[str, str]] = set()
            chunk_counts: dict[str, int] = {}
            if existing_card_ids:
                link_rows = (
                    await sess.execute(
                        select(CardNiche.card_id, CardNiche.niche_id).where(
                            CardNiche.card_id.in_(existing_card_ids)
                        )
                    )
                ).all()
                existing_links = {(str(cid), str(nid)) for cid, nid in link_rows}

                cnt_rows = (
                    await sess.execute(
                        select(CardChunk.card_id, func.count(CardChunk.id))
                        .where(CardChunk.card_id.in_(existing_card_ids))
                        .group_by(CardChunk.card_id)
                    )
                ).all()
                chunk_counts = {str(cid): int(cnt) for cid, cnt in cnt_rows}

            cards_to_add: list[Card] = []
            niches_to_add: list[Niche] = []
            sources_to_add: list[CardSource] = []
            links_to_add: list[CardNiche] = []
            pending_chunks: list[tuple[str, str, str, int, str, str, bool]] = []

            for item, clean_title, clean_sum, clean_raw, item_blocked, fp in sanitized_items:
                # 1. URL deduplication check
                if item.url in existing_urls:
                    deduped += 1
                    continue
                existing_urls.add(item.url)

                # 2. Canonical fingerprint deduplication (merges multi-platform sightings!)
                card = cards_by_fp.get(fp)
                if card is None:
                    card_id = _card_id_from_fp(fp)
                    card = Card(
                        id=card_id,
                        canonical_name=clean_title[:200],
                        summary=clean_sum,
                        cleaned_text=clean_raw,
                        stage=item.stage,
                        funding_usd=item.funding_usd,
                        dedupe_fingerprint=fp,
                    )
                    cards_by_fp[fp] = card
                    cards_to_add.append(card)
                    added += 1
                else:
                    deduped += 1

                # Attach platform source record (supports Evidence Gate >=2 platforms)
                pub_dt = None
                if item.published_at:
                    try:
                        pub_dt = datetime.fromisoformat(item.published_at)
                        if pub_dt.tzinfo is None:
                            pub_dt = pub_dt.replace(tzinfo=UTC)
                    except ValueError:
                        pub_dt = None

                src_id = str(uuid.uuid4())
                sources_to_add.append(
                    CardSource(
                        id=src_id,
                        card_id=card.id,
                        ingestion_run_id=run_id,
                        platform=item.platform,
                        external_id=item.external_id,
                        url=item.url,
                        published_at=pub_dt,
                    )
                )

                # Tag niches atomically (1NF/3NF)
                for idx, tag in enumerate(item.niche_hints[:5]):
                    slug = re.sub(r"[^a-z0-9_-]+", "-", tag.lower()).strip("-")
                    if not slug:
                        continue
                    niche = niches_by_slug.get(slug)
                    if niche is None:
                        niche = Niche(
                            id=str(uuid.uuid4()),
                            slug=slug,
                            name=slug.replace("-", " ").title(),
                            size=1,
                        )
                        niches_by_slug[slug] = niche
                        niches_to_add.append(niche)
                    pair = (card.id, niche.id)
                    if pair not in existing_links:
                        existing_links.add(pair)
                        links_to_add.append(
                            CardNiche(
                                card_id=card.id,
                                niche_id=niche.id,
                                is_primary=(idx == 0),
                            )
                        )

                # Chunk sanitized text preserving card_id#cN provenance
                offset = chunk_counts.get(card.id, 0)
                item_chunks = chunk_text(clean_raw)
                chunk_counts[card.id] = offset + len(item_chunks)

                for c_idx, c_text in enumerate(item_chunks, start=offset):
                    chunk_id = f"{card.id}#c{c_idx}"
                    embed_input = f"{card.canonical_name}. {c_text}"
                    pending_chunks.append(
                        (
                            chunk_id,
                            card.id,
                            src_id,
                            c_idx,
                            c_text,
                            embed_input,
                            item_blocked == 0,
                        )
                    )
                    indexed_chunks += 1

            # Batch-compute embeddings once across all new chunks
            chunks_to_add: list[CardChunk] = []
            if pending_chunks:
                vectors, model_name = await self._embedder.embed_batch(
                    [row[5] for row in pending_chunks],
                    is_query=False,
                )
                for (chunk_id, cid, sid, c_idx, c_text, _inp, clean_flag), vec in zip(
                    pending_chunks, vectors, strict=True
                ):
                    chunks_to_add.append(
                        CardChunk(
                            id=chunk_id,
                            card_id=cid,
                            card_source_id=sid,
                            chunk_index=c_idx,
                            chunk_text=c_text,
                            embedding=vec,
                            embedding_model=model_name,
                            sanitized_clean=clean_flag,
                        )
                    )

            if cards_to_add or niches_to_add:
                sess.add_all(cards_to_add)
                sess.add_all(niches_to_add)
                await sess.flush()
            if sources_to_add or links_to_add:
                sess.add_all(sources_to_add)
                sess.add_all(links_to_add)
                await sess.flush()
            if chunks_to_add:
                sess.add_all(chunks_to_add)

            run.added_count = added
            run.deduped_count = deduped
            run.blocked_injection_count = blocked_injections
            run.status = "completed"
            run.completed_at = datetime.now(UTC)

        if added > 0:
            M6_INGEST_CARDS_TOTAL.labels(outcome="added").inc(added)
        if deduped > 0:
            M6_INGEST_CARDS_TOTAL.labels(outcome="deduped").inc(deduped)
        if blocked_injections > 0:
            M6_INGEST_BLOCKED_INJECTIONS.inc(blocked_injections)

        kb_snapshot_version = "v1"
        if self._cache is not None:
            if added > 0 or indexed_chunks > 0:
                kb_snapshot_version = await self._cache.bump_kb_snapshot_version()
            else:
                kb_snapshot_version = await self._cache.get_kb_snapshot_version()

        debug_log(
            "M6_RAG",
            "INGEST_BATCH",
            "Completed sanitized bulk KB batch ingestion",
            platform=source_platform,
            fetched=len(items),
            added=added,
            deduped=deduped,
            chunks=indexed_chunks,
            blocked_injections=blocked_injections,
            snapshot=kb_snapshot_version,
        )
        return {
            "ingestion_run_id": run_id,
            "fetched": len(items),
            "added_cards": added,
            "deduped": deduped,
            "indexed_chunks": indexed_chunks,
            "blocked_injections": blocked_injections,
            "kb_snapshot_version": kb_snapshot_version,
        }
