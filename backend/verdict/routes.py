"""FastAPI routes for M11 Deterministic Verdict Engine."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from backend.verdict.controller import VerdictController
from backend.verdict.schemas import VerdictRequest, WhatIfRequest

router = APIRouter(tags=["verdict"])


def get_verdict_controller() -> VerdictController:
    return VerdictController()


@router.post("/verdict")
async def post_verdict(
    payload: VerdictRequest,
    controller: VerdictController = Depends(get_verdict_controller),
) -> JSONResponse:
    return controller.compute_verdict(payload)


@router.post("/whatif")
async def post_whatif(
    payload: WhatIfRequest,
    controller: VerdictController = Depends(get_verdict_controller),
) -> JSONResponse:
    return controller.compute_whatif(payload)
