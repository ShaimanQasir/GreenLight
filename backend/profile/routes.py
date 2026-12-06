"""FastAPI routes for M2 Profile, Session, Ideas & Versioned Cache."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from backend.profile.controller import ProfileController
from backend.profile.schemas import (
    CreateIdeaDTO,
    ForkIdeaVersionDTO,
    OAuthUserDTO,
    PersistVerdictDTO,
    ProfileUpdateDTO,
    RegisterUserDTO,
    VerifyCredentialsDTO,
)

router = APIRouter(tags=["profile-and-history"])


def get_controller(request: Request) -> ProfileController:
    return request.app.state.controller


@router.post("/internal/auth/register")
async def register(
    dto: RegisterUserDTO,
    ctrl: ProfileController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.register(dto)


@router.post("/internal/auth/verify")
async def verify(
    dto: VerifyCredentialsDTO,
    ctrl: ProfileController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.verify_login(dto)


@router.post("/internal/auth/oauth")
async def oauth_login(
    dto: OAuthUserDTO,
    ctrl: ProfileController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.oauth_login(dto)


@router.get("/internal/profiles/{user_id}")
async def get_profile(
    user_id: str,
    ctrl: ProfileController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.get_profile(user_id)


@router.put("/internal/profiles/{user_id}")
async def update_profile(
    user_id: str,
    dto: ProfileUpdateDTO,
    ctrl: ProfileController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.update_profile(user_id, dto)


@router.post("/internal/ideas")
async def create_idea(
    dto: CreateIdeaDTO,
    ctrl: ProfileController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.create_idea(dto)


@router.post("/internal/ideas/{idea_id}/versions")
async def fork_version(
    idea_id: str,
    dto: ForkIdeaVersionDTO,
    ctrl: ProfileController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.fork_idea_version(idea_id, dto)


@router.post("/internal/verdicts")
async def persist_verdict(
    dto: PersistVerdictDTO,
    ctrl: ProfileController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.persist_verdict(dto)


@router.get("/internal/verdicts/cache")
async def check_verdict_cache(
    idea_text: str = Query(...),
    profile_version: int = Query(..., ge=1),
    rubric_bundle_version: str = Query("r1"),
    engine_version: str = Query("m11@v1"),
    kb_snapshot_version: str | None = Query(None),
    ctrl: ProfileController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.lookup_cache(
        idea_text=idea_text,
        profile_version=profile_version,
        rubric_bundle_version=rubric_bundle_version,
        engine_version=engine_version,
        kb_snapshot_version=kb_snapshot_version,
    )


@router.get("/internal/ideas")
async def list_ideas(
    user_id: str = Query(...),
    ctrl: ProfileController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.list_ideas(user_id)


@router.get("/internal/ideas/{idea_id}/versions")
async def get_versions(
    idea_id: str,
    user_id: str = Query(...),
    ctrl: ProfileController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.get_versions(idea_id, user_id)


@router.get("/internal/compare")
async def compare(
    user_id: str = Query(...),
    idea_a: str = Query(...),
    idea_b: str = Query(...),
    ctrl: ProfileController = Depends(get_controller),
) -> JSONResponse:
    return await ctrl.compare_ideas(user_id, idea_a, idea_b)
