"""CI retrieval gate test validating Recall@5 >= 0.85 across 20 queries."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from backend.rag.ingest_cli import generate_seed_corpus
from backend.rag.main import build_rag_app
from backend.rag.pgvector_store import PgVectorStore
from backend.shared.database import Base, DatabaseManager
from fakeredis import aioredis as fake_aioredis
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.asyncio
async def test_retrieval_recall_at_5_gate() -> None:
    """Ensure hybrid search maintains Recall@5 >= 0.85 against hand-written queries."""
    db = DatabaseManager("sqlite+aiosqlite:///:memory:")
    async with db.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    redis = fake_aioredis.FakeRedis(decode_responses=True)
    vs = PgVectorStore(db)
    app = build_rag_app(db=db, redis_client=redis, vector_store=vs)

    queries_path = REPO_ROOT / "eval" / "retrieval_queries.jsonl"
    queries = [
        json.loads(line)
        for line in queries_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(queries) >= 20

    with TestClient(app) as client:
        seed_items = [item.model_dump(mode="json") for item in generate_seed_corpus(150)]
        ing = client.post("/ingest", json={"source_platform": "seed", "items": seed_items})
        assert ing.status_code == 201

        hits = 0
        for row in queries:
            resp = client.post("/search", json={"query": row["query"], "top_k": 5})
            assert resp.status_code == 200
            joined = " ".join(chunk["quote"] for chunk in resp.json()["data"]).lower()
            if row["expected_term"].lower() in joined:
                hits += 1

        recall_at_5 = hits / len(queries)
        assert recall_at_5 >= 0.85, f"Recall@5 gate failed: {recall_at_5:.2f}"

    await redis.flushall()
