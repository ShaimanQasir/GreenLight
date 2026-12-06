"""Routes, entrypoint, and Dockerfile for M10 Scoring Model Server."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.responses import JSONResponse

from backend.scorer.schemas import ScoreRequestDTO
from backend.scorer.service import _GGUF_INFER_LOCK, ScoringService, _load_gguf_model
from backend.shared.app_factory import create_pooled_http_client, create_service_app
from backend.shared.config import BaseServiceSettings, get_settings
from backend.shared.llm_client import HostedLLMClient
from backend.shared.responses import ok

router = APIRouter(tags=["scoring-model"])


def get_scoring_svc(request: Request) -> ScoringService:
    return request.app.state.scoring_svc


@router.post("/score")
async def score(
    dto: ScoreRequestDTO,
    svc: ScoringService = Depends(get_scoring_svc),
) -> JSONResponse:
    res = await svc.score_dimension(dto)
    return ok(data=res, message="Dimension scored")


def build_scorer_app(
    *,
    settings: BaseServiceSettings | None = None,
    llm_client: HostedLLMClient | None = None,
) -> FastAPI:
    cfg = settings or get_settings()
    owned_client = create_pooled_http_client(timeout=20.0) if llm_client is None else None
    resolved_llm = llm_client or HostedLLMClient(cfg, http_client=owned_client)
    svc = ScoringService(settings=cfg, llm_client=resolved_llm)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.scoring_svc = svc
        warmup_task: asyncio.Task[None] | None = None
        if (
            not cfg.llm_mock_mode
            and cfg.local_gguf_model_path
            and Path(cfg.local_gguf_model_path).exists()
        ):
            async def _warm_gguf() -> None:
                async with _GGUF_INFER_LOCK:
                    llm = await asyncio.to_thread(_load_gguf_model, cfg.local_gguf_model_path)
                    if llm is not None:
                        await asyncio.to_thread(
                            llm.create_chat_completion,
                            messages=[{"role": "user", "content": "hi"}],
                            max_tokens=1,
                            temperature=0.0,
                        )

            warmup_task = asyncio.create_task(_warm_gguf())
        try:
            yield
        finally:
            if warmup_task is not None and not warmup_task.done():
                warmup_task.cancel()
            if owned_client is not None:
                await owned_client.aclose()

    application = create_service_app(
        title="Greenlight Scoring Server (M10)",
        version="1.0.0",
        lifespan=lifespan,
        settings=cfg,
    )
    application.include_router(router)
    return application


app = build_scorer_app()
