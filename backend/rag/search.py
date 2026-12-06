"""M6 Hybrid Search (PostgreSQL pgvector + GIN/BM25 + RRF + Diversity Rerank + Snapshot Cache)."""

from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Any

from prometheus_client import Counter, Histogram
from sqlalchemy import func, select

from backend.profile.models import Card, CardChunk, CardNiche, CardSource, Niche
from backend.rag.embedder import EmbeddingProvider, bm25_like_score, tokenize
from backend.rag.pgvector_store import PgVectorStore
from backend.rag.schemas import SearchKBRequestDTO
from backend.shared.database import DatabaseManager
from backend.shared.logging import debug_log
from backend.shared.redis_client import VersionedCache, build_kb_cache_key
from backend.shared.schemas import EvidenceItem

M6_SEARCH_REQUESTS = Counter(
    "m6_search_requests_total",
    "Total M6 hybrid search requests",
    ["cache_hit"],
)
M6_SEARCH_LATENCY = Histogram(
    "m6_search_latency_seconds",
    "Latency distribution of M6 hybrid search queries",
)


class HybridSearchService:
    """Combines pgvector semantic retrieval, lexical BM25/FTS, RRF, and card-diverse reranking."""

    def __init__(
        self,
        *,
        db: DatabaseManager,
        vector_store: PgVectorStore | None = None,
        cache: VersionedCache | None = None,
        embedder: EmbeddingProvider | None = None,
    ) -> None:
        self._db = db
        self._vectors = vector_store or PgVectorStore(db)
        self._cache = cache
        self._embedder = embedder or EmbeddingProvider()

    async def search(self, dto: SearchKBRequestDTO) -> tuple[list[dict[str, Any]], bool]:
        t0 = time.perf_counter()
        snapshot_ver = (
            await self._cache.get_kb_snapshot_version() if self._cache is not None else "v1"
        )
        filters = {
            "source": dto.source,
            "niche": dto.niche,
            "date_from": dto.date_from,
            "date_to": dto.date_to,
            "top_k": dto.top_k,
            "diversify": dto.diversify_cards,
        }
        cache_key = build_kb_cache_key(
            query=dto.query,
            filters=filters,
            kb_snapshot_version=snapshot_ver,
        )
        if not dto.bypass_cache and self._cache is not None:
            cached, hit = await self._cache.get_json(cache_key)
            if hit and isinstance(cached, list):
                await self._cache.record_kb_cache_event(hit=True)
                M6_SEARCH_REQUESTS.labels(cache_hit="true").inc()
                M6_SEARCH_LATENCY.observe(time.perf_counter() - t0)
                debug_log(
                    "M6_RAG",
                    "SEARCH_CACHE_HIT",
                    "Served KB search from Redis cache",
                    hits=len(cached),
                    snapshot=snapshot_ver,
                )
                return cached, True

        candidate_limit = max(24, dto.top_k * 5)
        q_vec, _model_name = await self._embedder.embed_text(dto.query, is_query=True)
        dense_hits = await self._vectors.search_dense(
            query_vector=q_vec,
            limit=candidate_limit,
            source=dto.source,
            niche=dto.niche,
        )

        # On PostgreSQL, bound lexical candidate loading via GIN tsvector instead of full-table scan
        lexical_ids: list[str] = []
        if self._db.engine.dialect.name == "postgresql":
            lexical_hits = await self._vectors.search_lexical(
                query=dto.query,
                limit=candidate_limit,
                source=dto.source,
                niche=dto.niche,
                date_from=dto.date_from,
                date_to=dto.date_to,
            )
            lexical_ids = [cid for cid, _rank in lexical_hits]
            candidate_ids = list(dict.fromkeys([cid for cid, _sim in dense_hits] + lexical_ids))
            if not candidate_ids:
                if self._cache is not None and not dto.bypass_cache:
                    await self._cache.record_kb_cache_event(hit=False)
                    await self._cache.set_json(cache_key, [], ttl_seconds=21600)
                M6_SEARCH_REQUESTS.labels(cache_hit="false").inc()
                M6_SEARCH_LATENCY.observe(time.perf_counter() - t0)
                debug_log("M6_RAG", "SEARCH_EMPTY", "No dense or lexical candidate chunks matched")
                return [], False

        async with self._db.session() as sess:
            stmt = (
                select(CardChunk, Card, CardSource)
                .join(Card, CardChunk.card_id == Card.id)
                .outerjoin(CardSource, CardChunk.card_source_id == CardSource.id)
            )
            if self._db.engine.dialect.name == "postgresql":
                stmt = stmt.where(CardChunk.id.in_(candidate_ids))
            if dto.source:
                stmt = stmt.where(CardSource.platform == dto.source)
            if dto.niche:
                stmt = (
                    stmt.join(CardNiche, CardNiche.card_id == Card.id)
                    .join(Niche, CardNiche.niche_id == Niche.id)
                    .where(Niche.slug == dto.niche)
                )

            rows = (await sess.execute(stmt)).all()

        chunk_map: dict[str, tuple[CardChunk, Card, CardSource | None]] = {}
        lexical_scored: list[tuple[str, float]] = []
        q_tokens = tokenize(dto.query)
        q_bigrams = {f"{q_tokens[i]}_{q_tokens[i + 1]}" for i in range(len(q_tokens) - 1)}
        now_dt = datetime.now(UTC)

        for chunk, card, src in rows:
            pub_str = src.published_at.date().isoformat() if src and src.published_at else None
            if dto.date_from and pub_str and pub_str < dto.date_from:
                continue
            if dto.date_to and pub_str and pub_str > dto.date_to:
                continue
            chunk_map[chunk.id] = (chunk, card, src)
            lex = bm25_like_score(q_tokens, f"{card.canonical_name} {chunk.chunk_text}")
            if lex > 0:
                lexical_scored.append((chunk.id, lex))

        lexical_scored.sort(key=lambda pair: -pair[1])

        # Reciprocal Rank Fusion (RRF, k=60)
        rrf_scores: dict[str, float] = {}
        for rank, (cid, _sim) in enumerate(dense_hits, start=1):
            if cid in chunk_map:
                rrf_scores[cid] = rrf_scores.get(cid, 0.0) + (1.0 / (60.0 + rank))
        for rank, (cid, _lex) in enumerate(lexical_scored[:candidate_limit], start=1):
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + (1.0 / (60.0 + rank))

        # Cross-signal rerank: RRF + unigram coverage + bigram phrase match
        # + recency - unsanitized penalty (filtering pure low-similarity noise)
        dense_sim_map = {cid: float(sim) for cid, sim in dense_hits}
        lex_id_set = {cid for cid, _lex in lexical_scored}
        reranked: list[tuple[str, float]] = []
        q_set = set(q_tokens)
        for cid, rrf_val in rrf_scores.items():
            chunk, card, src_opt = chunk_map[cid]
            doc_tokens = tokenize(f"{card.canonical_name} {chunk.chunk_text}")
            doc_set = set(doc_tokens)
            overlap = len(q_set & doc_set) / max(1, len(q_set))

            if (
                cid not in lex_id_set
                and overlap == 0.0
                and dense_sim_map.get(cid, 0.0) < 0.25
            ):
                continue

            phrase_bonus = 0.0
            if q_bigrams:
                doc_bigrams = {
                    f"{doc_tokens[i]}_{doc_tokens[i + 1]}" for i in range(len(doc_tokens) - 1)
                }
                phrase_bonus = 0.35 * (len(q_bigrams & doc_bigrams) / len(q_bigrams))

            freshness_bonus = 0.0
            if src_opt and src_opt.published_at:
                pub = (
                    src_opt.published_at
                    if src_opt.published_at.tzinfo is not None
                    else src_opt.published_at.replace(tzinfo=UTC)
                )
                age_days = max(0.0, (now_dt - pub).total_seconds() / 86400.0)
                if age_days <= 90.0:
                    freshness_bonus = 0.12 * (1.0 - age_days / 90.0)

            raw_score = rrf_val * 50.0 + overlap * 0.8 + phrase_bonus + freshness_bonus
            if not chunk.sanitized_clean:
                raw_score *= 0.75
            reranked.append((cid, round(raw_score, 4)))

        reranked.sort(key=lambda pair: -pair[1])

        # Card-level MMR/diversity pass: prefer 1 chunk per distinct card before backfilling
        selected: list[tuple[str, float]] = []
        if dto.diversify_cards and len(reranked) > 1:
            seen_cards: set[str] = set()
            deferred: list[tuple[str, float]] = []
            for cid, f_score in reranked:
                chunk, card, _src = chunk_map[cid]
                if card.id not in seen_cards:
                    seen_cards.add(card.id)
                    selected.append((cid, f_score))
                else:
                    deferred.append((cid, f_score))
                if len(selected) >= dto.top_k:
                    break
            if len(selected) < dto.top_k:
                selected.extend(deferred[: dto.top_k - len(selected)])
        else:
            selected = reranked[: dto.top_k]

        now_iso = datetime.now(UTC).isoformat()
        results: list[dict[str, Any]] = []
        for cid, f_score in selected[: dto.top_k]:
            chunk, card, src_opt = chunk_map[cid]
            item = EvidenceItem(
                evidence_id=chunk.id,
                card_id=card.id,
                quote=chunk.chunk_text[:280],
                source=src_opt.platform if src_opt else "unknown",
                url=src_opt.url if src_opt else "",
                retrieved_at=now_iso,
                score=f_score,
                published_at=(
                    src_opt.published_at.date().isoformat()
                    if src_opt and src_opt.published_at
                    else None
                ),
            )
            results.append(item.model_dump(mode="json"))

        if self._cache is not None and not dto.bypass_cache:
            await self._cache.record_kb_cache_event(hit=False)
            await self._cache.set_json(cache_key, results, ttl_seconds=21600)
        M6_SEARCH_REQUESTS.labels(cache_hit="false").inc()
        M6_SEARCH_LATENCY.observe(time.perf_counter() - t0)
        debug_log(
            "M6_RAG",
            "HYBRID_SEARCH",
            "Completed dense+lexical hybrid retrieval",
            dialect=self._db.engine.dialect.name,
            dense=len(dense_hits),
            lexical=len(lexical_ids),
            loaded_rows=len(rows),
            returned=len(results),
            snapshot=snapshot_ver,
        )
        return results, False

    async def get_chunks_by_ids(self, evidence_ids: list[str]) -> list[dict[str, Any]]:
        if not evidence_ids:
            return []
        async with self._db.session() as sess:
            rows = (
                await sess.execute(
                    select(CardChunk, Card, CardSource)
                    .join(Card, CardChunk.card_id == Card.id)
                    .outerjoin(CardSource, CardChunk.card_source_id == CardSource.id)
                    .where(CardChunk.id.in_(evidence_ids))
                )
            ).all()
        now_iso = datetime.now(UTC).isoformat()
        return [
            EvidenceItem(
                evidence_id=chunk.id,
                card_id=card.id,
                quote=chunk.chunk_text,
                source=src.platform if src else "unknown",
                url=src.url if src else "",
                retrieved_at=now_iso,
            ).model_dump(mode="json")
            for chunk, card, src in rows
        ]

    async def get_coverage_stats(self) -> dict[str, Any]:
        async with self._db.session() as sess:
            total_cards = int((await sess.execute(select(func.count(Card.id)))).scalar() or 0)
            total_chunks = int((await sess.execute(select(func.count(CardChunk.id)))).scalar() or 0)
            plat_rows = (
                await sess.execute(
                    select(CardSource.platform, func.count(CardSource.id)).group_by(
                        CardSource.platform
                    )
                )
            ).all()
        snapshot_ver = (
            await self._cache.get_kb_snapshot_version() if self._cache is not None else "v1"
        )
        return {
            "kb_snapshot_version": snapshot_ver,
            "total_cards": total_cards,
            "total_chunks": total_chunks,
            "platforms": {str(p): int(c) for p, c in plat_rows},
        }
