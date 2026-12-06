"""PostgreSQL pgvector dense similarity store (with SQLite ORM cosine fallback for tests)."""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from sqlalchemy import select, text

from backend.profile.models import CardChunk, CardNiche, CardSource, Niche
from backend.rag.embedder import cosine_similarity
from backend.shared.database import DatabaseManager

_FTS_TOKEN_RE = re.compile(r"[a-z0-9]+")


class PgVectorStore:
    """Queries 384-d embeddings stored directly in card_chunks inside PostgreSQL."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    async def ensure_index(self) -> None:
        """Ensure pgvector extension, HNSW index, and GIN FTS indexes exist on Postgres."""
        if self._db.engine.dialect.name != "postgresql":
            return
        async with self._db.engine.begin() as conn:
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            await conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS idx_card_chunks_embedding_hnsw "
                    "ON card_chunks USING hnsw (embedding vector_cosine_ops)"
                )
            )
            await conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS idx_card_chunks_tsv "
                    "ON card_chunks USING gin "
                    "(to_tsvector('english', coalesce(chunk_text, '')))"
                )
            )
            await conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS idx_cards_name_tsv "
                    "ON cards USING gin "
                    "(to_tsvector('english', coalesce(canonical_name, '')))"
                )
            )

    async def search_lexical(
        self,
        *,
        query: str,
        limit: int = 25,
        source: str | None = None,
        niche: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> list[tuple[str, float]]:
        """Execute bounded PostgreSQL tsvector/GIN full-text candidate retrieval."""
        if self._db.engine.dialect.name != "postgresql" or not query.strip():
            return []

        tokens = list(dict.fromkeys(_FTS_TOKEN_RE.findall(query.lower())))[:16]
        web_query = " OR ".join(tokens) if tokens else query.strip()

        joins = ["JOIN cards c ON cc.card_id = c.id"]
        wheres = [
            "("
            "to_tsvector('english', coalesce(cc.chunk_text, '')) @@ q.tsq "
            "OR to_tsvector('english', coalesce(c.canonical_name, '')) @@ q.tsq"
            ")"
        ]
        params: dict[str, Any] = {"q": web_query, "limit": limit}

        if source or date_from or date_to:
            joins.append("LEFT JOIN card_sources cs ON cc.card_source_id = cs.id")
        if source:
            wheres.append("cs.platform = :source")
            params["source"] = source
        if date_from:
            wheres.append("cs.published_at >= CAST(:date_from AS date)")
            params["date_from"] = date.fromisoformat(date_from[:10])
        if date_to:
            wheres.append("cs.published_at < (CAST(:date_to AS date) + INTERVAL '1 day')")
            params["date_to"] = date.fromisoformat(date_to[:10])
        if niche:
            joins.append("JOIN card_niches cn ON cn.card_id = cc.card_id")
            joins.append("JOIN niches n ON cn.niche_id = n.id")
            wheres.append("n.slug = :niche")
            params["niche"] = niche

        join_sql = " ".join(joins)
        where_sql = " AND ".join(wheres)
        sql = text(
            f"""
            WITH q AS (SELECT websearch_to_tsquery('english', :q) AS tsq)
            SELECT cc.id,
                   ts_rank(
                       to_tsvector(
                           'english',
                           coalesce(c.canonical_name, '')
                           || ' '
                           || coalesce(cc.chunk_text, '')
                       ),
                       q.tsq
                   ) AS lex_rank
            FROM card_chunks cc
            {join_sql}
            CROSS JOIN q
            WHERE {where_sql}
            ORDER BY lex_rank DESC
            LIMIT :limit
            """
        )
        async with self._db.session() as sess:
            rows = (await sess.execute(sql, params)).all()
        return [(str(row[0]), float(row[1])) for row in rows]

    async def search_dense(
        self,
        *,
        query_vector: list[float],
        limit: int = 25,
        source: str | None = None,
        niche: str | None = None,
    ) -> list[tuple[str, float]]:
        """Execute pgvector <=> cosine similarity search on Postgres or ORM cosine fallback."""
        if self._db.engine.dialect.name == "postgresql":
            return await self._search_postgres_pgvector(
                query_vector=query_vector,
                limit=limit,
                source=source,
                niche=niche,
            )
        return await self._search_sqlite_cosine(
            query_vector=query_vector,
            limit=limit,
            source=source,
            niche=niche,
        )

    async def _search_postgres_pgvector(
        self,
        *,
        query_vector: list[float],
        limit: int,
        source: str | None,
        niche: str | None,
    ) -> list[tuple[str, float]]:
        vec_literal = "[" + ",".join(str(float(x)) for x in query_vector) + "]"
        joins = []
        wheres = []
        params: dict[str, Any] = {"qvec": vec_literal, "limit": limit}

        if source:
            joins.append("LEFT JOIN card_sources cs ON cc.card_source_id = cs.id")
            wheres.append("cs.platform = :source")
            params["source"] = source
        if niche:
            joins.append("JOIN card_niches cn ON cn.card_id = cc.card_id")
            joins.append("JOIN niches n ON cn.niche_id = n.id")
            wheres.append("n.slug = :niche")
            params["niche"] = niche

        join_sql = " ".join(joins)
        where_sql = ("WHERE " + " AND ".join(wheres)) if wheres else ""
        sql = text(
            f"""
            SELECT cc.id, 1.0 - (cc.embedding <=> CAST(:qvec AS vector)) AS sim
            FROM card_chunks cc
            {join_sql}
            {where_sql}
            ORDER BY cc.embedding <=> CAST(:qvec AS vector)
            LIMIT :limit
            """
        )
        async with self._db.session() as sess:
            rows = (await sess.execute(sql, params)).all()
        return [(str(row[0]), float(row[1])) for row in rows]

    async def _search_sqlite_cosine(
        self,
        *,
        query_vector: list[float],
        limit: int,
        source: str | None,
        niche: str | None,
    ) -> list[tuple[str, float]]:
        async with self._db.session() as sess:
            stmt = select(CardChunk.id, CardChunk.embedding)
            if source:
                stmt = stmt.outerjoin(
                    CardSource, CardChunk.card_source_id == CardSource.id
                ).where(CardSource.platform == source)
            if niche:
                stmt = (
                    stmt.join(CardNiche, CardNiche.card_id == CardChunk.card_id)
                    .join(Niche, CardNiche.niche_id == Niche.id)
                    .where(Niche.slug == niche)
                )
            rows = (await sess.execute(stmt)).all()

        scored: list[tuple[str, float]] = []
        seen: set[str] = set()
        for cid, emb in rows:
            cid_str = str(cid)
            if cid_str in seen or not emb:
                continue
            seen.add(cid_str)
            scored.append((cid_str, cosine_similarity(query_vector, [float(v) for v in emb])))
        scored.sort(key=lambda pair: -pair[1])
        return scored[:limit]
