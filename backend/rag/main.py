"""FastAPI controller, routes, and RAGOps endpoints for backend/rag (M6 & M6i)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.responses import JSONResponse

from backend.rag.embedder import EmbeddingProvider
from backend.rag.ingestion import IngestionService
from backend.rag.pgvector_store import PgVectorStore
from backend.rag.ragops import RAGOpsService
from backend.rag.schemas import (
    ChunkFetchRequestDTO,
    IngestBatchRequestDTO,
    RAGOpsEvalRequestDTO,
    RAGOpsGroundingRequestDTO,
    SearchKBRequestDTO,
)
from backend.rag.search import HybridSearchService
from backend.shared.app_factory import create_pooled_http_client, create_service_app
from backend.shared.config import BaseServiceSettings, get_settings
from backend.shared.database import DatabaseManager
from backend.shared.redis_client import VersionedCache
from backend.shared.responses import created, ok

router = APIRouter(tags=["rag-knowledge-base"])


def get_search_svc(request: Request) -> HybridSearchService:
    return request.app.state.search_svc


def get_ingest_svc(request: Request) -> IngestionService:
    return request.app.state.ingest_svc


def get_ragops_svc(request: Request) -> RAGOpsService:
    return request.app.state.ragops_svc


@router.post("/ingest")
async def ingest_items(
    dto: IngestBatchRequestDTO,
    svc: IngestionService = Depends(get_ingest_svc),
) -> JSONResponse:
    data = await svc.ingest_batch(source_platform=dto.source_platform, items=dto.items)
    return created(data=data, message="Ingestion completed cleanly")


@router.post("/search")
async def search_kb(
    dto: SearchKBRequestDTO,
    svc: HybridSearchService = Depends(get_search_svc),
) -> JSONResponse:
    items, cache_hit = await svc.search(dto)
    return ok(
        data=items,
        message="Search completed",
        headers={"X-Cache-Hit": "true" if cache_hit else "false"},
    )


@router.post("/chunks/verify")
async def fetch_chunks(
    dto: ChunkFetchRequestDTO,
    svc: HybridSearchService = Depends(get_search_svc),
) -> JSONResponse:
    items = await svc.get_chunks_by_ids(dto.evidence_ids)
    return ok(data=items, message="Chunks resolved")


@router.get("/stats")
async def kb_stats(svc: HybridSearchService = Depends(get_search_svc)) -> JSONResponse:
    stats = await svc.get_coverage_stats()
    return ok(data=stats, message="Knowledge base coverage stats")


@router.get("/snapshot")
async def kb_snapshot(svc: HybridSearchService = Depends(get_search_svc)) -> JSONResponse:
    stats = await svc.get_coverage_stats()
    return ok(
        data={"kb_snapshot_version": stats["kb_snapshot_version"]},
        message="Active Knowledge Base snapshot version",
    )


@router.get("/ragops/summary")
async def ragops_summary(svc: RAGOpsService = Depends(get_ragops_svc)) -> JSONResponse:
    data = await svc.get_ragops_summary()
    return ok(data=data, message="RAGOps telemetry and corpus health summary")


@router.post("/ragops/eval")
async def ragops_eval(
    dto: RAGOpsEvalRequestDTO | None = None,
    svc: RAGOpsService = Depends(get_ragops_svc),
) -> JSONResponse:
    req = dto or RAGOpsEvalRequestDTO()
    data = await svc.evaluate_retrieval(top_k=req.top_k, dataset_path=req.dataset_path)
    return ok(data=data, message="RAGOps retrieval evaluation completed")


@router.post("/ragops/grounding")
async def ragops_grounding(
    dto: RAGOpsGroundingRequestDTO,
    svc: RAGOpsService = Depends(get_ragops_svc),
) -> JSONResponse:
    data = await svc.audit_groundedness([c.model_dump(mode="json") for c in dto.claims])
    return ok(data=data, message="RAGOps grounding audit completed")


def build_rag_app(
    *,
    db: DatabaseManager | None = None,
    redis_client: aioredis.Redis | None = None,
    vector_store: PgVectorStore | None = None,
    http_client: httpx.AsyncClient | None = None,
    settings: BaseServiceSettings | None = None,
) -> FastAPI:
    cfg = settings or get_settings()
    db_mgr = db or DatabaseManager(cfg.database_url)
    r_client = redis_client or aioredis.from_url(cfg.redis_url, decode_responses=True)
    cache = VersionedCache(r_client)
    vs = vector_store or PgVectorStore(db_mgr)
    owned_client = create_pooled_http_client(timeout=20.0) if http_client is None else None
    client = http_client or owned_client
    embedder = EmbeddingProvider(settings=cfg, http_client=client)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        search_svc = HybridSearchService(
            db=db_mgr,
            vector_store=vs,
            cache=cache,
            embedder=embedder,
        )
        app.state.ingest_svc = IngestionService(
            db_mgr,
            vs,
            cache=cache,
            embedder=embedder,
        )
        app.state.search_svc = search_svc
        app.state.ragops_svc = RAGOpsService(
            db=db_mgr,
            search_svc=search_svc,
            cache=cache,
        )
        try:
            yield
        finally:
            if owned_client is not None:
                await owned_client.aclose()
            await db_mgr.dispose()

    async def readiness() -> dict[str, bool]:
        return {
            "postgres": await db_mgr.ping(),
            "redis": await cache.ping(),
        }

    application = create_service_app(
        title="Greenlight Knowledge Base RAG (M6)",
        version="1.0.0",
        readiness_check=readiness,
        lifespan=lifespan,
        settings=cfg,
    )
    application.include_router(router)
    return application


app = build_rag_app()
