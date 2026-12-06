"""Public API routes for M1 API Gateway (Project_Guide.pdf Section 3)."""

from __future__ import annotations

from fastapi import APIRouter, Body, Depends, Query, Request
from fastapi.responses import JSONResponse, StreamingResponse

from backend.gateway.auth import AuthUser, get_current_user
from backend.gateway.controller import GatewayController
from backend.gateway.rate_limit import rate_limit_tier
from backend.gateway.schemas import (
    BudgetApprovalRequest,
    ChallengeClaimRequest,
    ClarificationAnswerRequest,
    DiscoverRequest,
    GoogleAuthRequest,
    LoginRequest,
    LogoutRequest,
    ProfileUpdateRequest,
    RefreshTokenRequest,
    RegisterRequest,
    ValidateRequest,
    WhatIfApplyRequest,
)

router = APIRouter()


def get_controller(request: Request) -> GatewayController:
    return request.app.state.controller


# --- Auth ---
@router.post("/auth/register", dependencies=[Depends(rate_limit_tier("auth_per_minute"))])
async def register(
    dto: RegisterRequest,
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.register(dto)


@router.post("/auth/login", dependencies=[Depends(rate_limit_tier("auth_per_minute"))])
async def login(
    dto: LoginRequest,
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.login(dto)


@router.post("/auth/google", dependencies=[Depends(rate_limit_tier("auth_per_minute"))])
async def google_login(
    dto: GoogleAuthRequest,
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.google_auth(dto)


@router.post("/auth/refresh", dependencies=[Depends(rate_limit_tier("auth_per_minute"))])
async def refresh_token(
    dto: RefreshTokenRequest,
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.refresh_token(dto)


@router.post("/auth/logout", dependencies=[Depends(rate_limit_tier("standard_per_minute"))])
async def logout(
    dto: LogoutRequest | None = Body(default=None),
    user: AuthUser = Depends(get_current_user),
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.logout(user, dto or LogoutRequest())


@router.get("/auth/me", dependencies=[Depends(rate_limit_tier("standard_per_minute"))])
async def me(
    user: AuthUser = Depends(get_current_user),
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.get_profile(user)


# --- Profile ---
@router.get("/profile", dependencies=[Depends(rate_limit_tier("standard_per_minute"))])
async def get_profile(
    user: AuthUser = Depends(get_current_user),
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.get_profile(user)


@router.put("/profile", dependencies=[Depends(rate_limit_tier("standard_per_minute"))])
async def update_profile(
    dto: ProfileUpdateRequest,
    user: AuthUser = Depends(get_current_user),
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.update_profile(user, dto)


# --- Workflows (Discover / Validate / Live Runs) ---
@router.post("/discover", dependencies=[Depends(rate_limit_tier("heavy_workflow_per_minute"))])
async def discover(
    dto: DiscoverRequest,
    user: AuthUser = Depends(get_current_user),
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.start_discover(user, dto)


@router.post("/validate", dependencies=[Depends(rate_limit_tier("heavy_workflow_per_minute"))])
async def validate(
    dto: ValidateRequest,
    user: AuthUser = Depends(get_current_user),
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.start_validate(user, dto)


@router.get("/runs/{run_id}", dependencies=[Depends(rate_limit_tier("standard_per_minute"))])
async def get_run(
    run_id: str,
    user: AuthUser = Depends(get_current_user),
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.get_run(user, run_id)


@router.get("/runs/{run_id}/events")
async def stream_run_events(
    run_id: str,
    user: AuthUser = Depends(get_current_user),
    ctrl: GatewayController = Depends(get_controller),
) -> StreamingResponse:
    return await ctrl.stream_run_events(user, run_id)


@router.post(
    "/runs/{run_id}/answer",
    dependencies=[Depends(rate_limit_tier("standard_per_minute"))],
)
async def answer_clarification(
    run_id: str,
    dto: ClarificationAnswerRequest,
    user: AuthUser = Depends(get_current_user),
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.answer_clarification(user, run_id, dto)


@router.post(
    "/runs/{run_id}/approve",
    dependencies=[Depends(rate_limit_tier("standard_per_minute"))],
)
async def approve_budget(
    run_id: str,
    dto: BudgetApprovalRequest,
    user: AuthUser = Depends(get_current_user),
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.approve_budget(user, run_id, dto)


# --- Ideas, Challenge, What-If & Compare ---
@router.post(
    "/ideas/{idea_id}/challenge",
    dependencies=[Depends(rate_limit_tier("heavy_workflow_per_minute"))],
)
async def challenge_claim(
    idea_id: str,
    dto: ChallengeClaimRequest,
    user: AuthUser = Depends(get_current_user),
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.challenge_claim(user, idea_id, dto)


@router.post(
    "/ideas/{idea_id}/whatif",
    dependencies=[Depends(rate_limit_tier("heavy_workflow_per_minute"))],
)
async def apply_whatif(
    idea_id: str,
    dto: WhatIfApplyRequest,
    user: AuthUser = Depends(get_current_user),
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.apply_whatif(user, idea_id, dto)


@router.get("/ideas", dependencies=[Depends(rate_limit_tier("standard_per_minute"))])
async def list_ideas(
    user: AuthUser = Depends(get_current_user),
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.list_ideas(user)


@router.get(
    "/ideas/{idea_id}/versions",
    dependencies=[Depends(rate_limit_tier("standard_per_minute"))],
)
async def get_idea_versions(
    idea_id: str,
    user: AuthUser = Depends(get_current_user),
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.get_idea_versions(user, idea_id)


@router.get("/compare", dependencies=[Depends(rate_limit_tier("standard_per_minute"))])
async def compare_ideas(
    idea_a: str = Query(...),
    idea_b: str = Query(...),
    user: AuthUser = Depends(get_current_user),
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.compare_ideas(user, idea_a, idea_b)


# --- Knowledge Base, Niches & AgenticOps ---
@router.get("/niches", dependencies=[Depends(rate_limit_tier("standard_per_minute"))])
async def list_niches(
    _user: AuthUser = Depends(get_current_user),
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.list_niches()


@router.get("/kb/search", dependencies=[Depends(rate_limit_tier("standard_per_minute"))])
async def search_kb(
    q: str = Query(..., min_length=2),
    source: str | None = Query(None),
    niche: str | None = Query(None),
    _user: AuthUser = Depends(get_current_user),
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.search_kb(q, source, niche)


@router.get("/kb/ragops", dependencies=[Depends(rate_limit_tier("standard_per_minute"))])
async def ragops_summary(
    _user: AuthUser = Depends(get_current_user),
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.get_ragops_summary()


@router.post(
    "/kb/ragops/eval",
    dependencies=[Depends(rate_limit_tier("heavy_workflow_per_minute"))],
)
async def run_ragops_eval(
    _user: AuthUser = Depends(get_current_user),
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.run_ragops_eval()


@router.get("/agentops/summary", dependencies=[Depends(rate_limit_tier("standard_per_minute"))])
async def agentops_summary(
    _user: AuthUser = Depends(get_current_user),
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.get_agentops_summary()


@router.post(
    "/agentops/eval",
    dependencies=[Depends(rate_limit_tier("heavy_workflow_per_minute"))],
)
async def agentops_eval(
    _user: AuthUser = Depends(get_current_user),
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.run_agentops_eval()


@router.post(
    "/agentops/drift",
    dependencies=[Depends(rate_limit_tier("heavy_workflow_per_minute"))],
)
async def agentops_drift(
    _user: AuthUser = Depends(get_current_user),
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.compute_agentops_drift()


@router.post(
    "/scouts/refresh",
    dependencies=[Depends(rate_limit_tier("heavy_workflow_per_minute"))],
)
async def scouts_refresh(
    _user: AuthUser = Depends(get_current_user),
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.refresh_live_scouts()


@router.get(
    "/runs/{run_id}/trace",
    dependencies=[Depends(rate_limit_tier("standard_per_minute"))],
)
async def run_trace(
    run_id: str,
    _user: AuthUser = Depends(get_current_user),
    ctrl: GatewayController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.get_run_trace(run_id)
