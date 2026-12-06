"""Controller layer for M2 validating inputs and returning unified ApiResponse envelopes."""

from __future__ import annotations

from fastapi.responses import JSONResponse

from backend.profile.schemas import (
    CreateIdeaDTO,
    ForkIdeaVersionDTO,
    OAuthUserDTO,
    PersistVerdictDTO,
    ProfileUpdateDTO,
    RegisterUserDTO,
    VerifyCredentialsDTO,
)
from backend.profile.services import IdeaVerdictService, ProfileService
from backend.shared.responses import created, ok


class ProfileController:
    """Coordinates auth, profile updates, idea history, and cache queries."""

    def __init__(self, profile_svc: ProfileService, idea_svc: IdeaVerdictService) -> None:
        self._profile_svc = profile_svc
        self._idea_svc = idea_svc

    async def register(self, dto: RegisterUserDTO) -> JSONResponse:
        data = await self._profile_svc.register_user(dto)
        return created(data=data, message="Account and initial profile created")

    async def verify_login(self, dto: VerifyCredentialsDTO) -> JSONResponse:
        data = await self._profile_svc.verify_credentials(dto)
        return ok(data=data, message="Credentials verified")

    async def oauth_login(self, dto: OAuthUserDTO) -> JSONResponse:
        data = await self._profile_svc.oauth_login_or_register(dto)
        return ok(data=data, message="OAuth account authenticated")

    async def get_profile(self, user_id: str) -> JSONResponse:
        data = await self._profile_svc.get_profile(user_id)
        return ok(data=data, message="Profile retrieved")

    async def update_profile(self, user_id: str, dto: ProfileUpdateDTO) -> JSONResponse:
        data = await self._profile_svc.update_profile(user_id, dto)
        return ok(data=data, message="Profile updated to new version")

    async def create_idea(self, dto: CreateIdeaDTO) -> JSONResponse:
        data = await self._idea_svc.create_idea(dto)
        return created(data=data, message="Idea created with version 1")

    async def fork_idea_version(self, idea_id: str, dto: ForkIdeaVersionDTO) -> JSONResponse:
        data = await self._idea_svc.fork_idea_version(idea_id, dto)
        return created(data=data, message="Forked new idea version")

    async def persist_verdict(self, dto: PersistVerdictDTO) -> JSONResponse:
        data = await self._idea_svc.persist_verdict(dto)
        return created(data=data, message="Verdict persisted and cached")

    async def lookup_cache(
        self,
        *,
        idea_text: str,
        profile_version: int,
        rubric_bundle_version: str = "r1",
        engine_version: str = "m11@v1",
        kb_snapshot_version: str | None = None,
    ) -> JSONResponse:
        res = await self._idea_svc.lookup_cached_verdict(
            idea_text=idea_text,
            profile_version=profile_version,
            rubric_bundle_version=rubric_bundle_version,
            engine_version=engine_version,
            kb_snapshot_version=kb_snapshot_version,
        )
        headers = {"X-Cache-Hit": "true" if res["cache_hit"] else "false"}
        return ok(
            data=res,
            message="Cache hit" if res["cache_hit"] else "Cache miss",
            headers=headers,
        )

    async def list_ideas(self, user_id: str) -> JSONResponse:
        data = await self._idea_svc.list_ideas(user_id)
        return ok(data=data, message="Ideas listed")

    async def get_versions(self, idea_id: str, user_id: str) -> JSONResponse:
        data = await self._idea_svc.get_versions(idea_id, user_id)
        return ok(data=data, message="Idea versions listed")

    async def compare_ideas(self, user_id: str, idea_a: str, idea_b: str) -> JSONResponse:
        data = await self._idea_svc.compare(user_id=user_id, idea_a_id=idea_a, idea_b_id=idea_b)
        return ok(data=data, message="Ideas compared")
