"""Tests for M7 Niche clustering/time-series, gap extraction, and computed features."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from backend.analyst.main import build_analyst_app
from backend.rag.ingestion import IngestionService
from backend.rag.pgvector_store import PgVectorStore
from backend.scouts.schemas import RawScoutItem
from backend.shared.database import Base, DatabaseManager
from backend.shared.schemas import EvidenceItem


@pytest.mark.asyncio
async def test_analyst_computes_monthly_trends_gaps_and_features() -> None:
    db = DatabaseManager("sqlite+aiosqlite:///:memory:")
    async with db.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    vs = PgVectorStore(db)
    ing = IngestionService(db, vs)
    await ing.ingest_batch(
        source_platform="mixed",
        items=[
            RawScoutItem(
                external_id="hn_1",
                platform="hackernews",
                title="Slow K8s Pod Inspector",
                summary="Manual kubectl describe is slow and painful",
                url="https://news.ycombinator.com/item?id=11",
                published_at="2026-01-15",
                fetched_at=datetime.now(UTC).isoformat(),
                raw_text="Manual kubectl describe is slow and painful for students.",
                niche_hints=["devtools"],
                stage="launched",
            ),
            RawScoutItem(
                external_id="gh_2",
                platform="github",
                title="K8s Policy Checker",
                summary="Missing visual trace of dropped traffic",
                url="https://github.com/org/k8s-policy",
                published_at="2026-03-10",
                fetched_at=datetime.now(UTC).isoformat(),
                raw_text="Missing visual trace makes NetworkPolicy debugging hard and slow.",
                niche_hints=["devtools"],
                stage="launched",
            ),
            RawScoutItem(
                external_id="rd_3",
                platform="reddit",
                title="Kind Calico Pain",
                summary="Broken egress rules are hard to verify",
                url="https://www.reddit.com/r/kubernetes/comments/1",
                published_at="2026-03-20",
                fetched_at=datetime.now(UTC).isoformat(),
                raw_text="Broken egress rules are hard to verify without a UI.",
                niche_hints=["devtools"],
            ),
        ],
    )

    app = build_analyst_app(db=db)
    with TestClient(app) as client:
        ref = client.post("/refresh")
        assert ref.status_code == 200
        assert ref.json()["data"]["niches_updated"] >= 1
        assert ref.json()["data"]["gaps_created"] >= 1

        niches = client.get("/niches").json()["data"]
        devtools = next(n for n in niches if n["slug"] == "devtools")
        assert devtools["lifecycle_stage"] == "rising"
        assert devtools["trend_slope"] > 0
        assert len(devtools["monthly_series"]) == 2
        assert len(devtools["gaps"]) == 1

        feat = client.post(
            "/features",
            json={
                "idea_text": "Visual NetworkPolicy debugger for kind clusters",
                "niche_slug": "devtools",
                "evidence": [
                    EvidenceItem(
                        evidence_id="card_1#c0",
                        card_id="card_1",
                        quote="Manual kubectl describe is slow and painful",
                        source="hackernews",
                        url="https://news.ycombinator.com/item?id=11",
                        retrieved_at="2026-11-10",
                    ).model_dump(mode="json"),
                    EvidenceItem(
                        evidence_id="card_2#c0",
                        card_id="card_2",
                        quote="NetworkPolicy debugging is hard",
                        source="github",
                        url="https://github.com/org/k8s-policy",
                        retrieved_at="2026-11-10",
                    ).model_dump(mode="json"),
                ],
            },
        )
        assert feat.status_code == 200
        fdata = feat.json()["data"]
        assert fdata["n_sources"] == 2
        assert fdata["n_platforms"] == 2
        assert fdata["complaint_count"] == 2
        assert fdata["trend_growth"] > 0
