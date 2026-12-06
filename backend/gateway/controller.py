"""Controller layer for M1 API Gateway validating frontend payloads and proxying cleanly."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

import redis.asyncio as aioredis
from fastapi.responses import JSONResponse, StreamingResponse

from backend.gateway.auth import AuthUser, TokenPair, TokenService
from backend.gateway.client import DownstreamClient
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
from backend.shared.config import BaseServiceSettings, get_settings
from backend.shared.logging import debug_log
from backend.shared.responses import UnauthorizedError, created, ok


class GatewayController:
    """Orchestrates public API validation, JWT issuance, downstream calls, and SSE streams."""

    def __init__(
        self,
        *,
        downstream: DownstreamClient,
        redis_client: aioredis.Redis,
        token_service: TokenService | None = None,
        settings: BaseServiceSettings | None = None,
    ) -> None:
        self._client = downstream
        self._redis = redis_client
        self._settings = settings or get_settings()
        self._tokens = token_service or TokenService(
            redis_client=redis_client,
            settings=self._settings,
        )

    @staticmethod
    def _auth_payload(data: dict[str, Any], pair: TokenPair) -> dict[str, Any]:
        return {
            "access_token": pair.access_token,
            "refresh_token": pair.refresh_token,
            "token": pair.access_token,
            "token_type": "bearer",
            "expires_in": pair.expires_in,
            "refresh_expires_in": pair.refresh_expires_in,
            **data,
        }

    async def register(self, dto: RegisterRequest) -> JSONResponse:
        res, _ = await self._client.request_json(
            method="POST",
            url=f"{self._settings.m2_profile_url}/internal/auth/register",
            json_body=dto.model_dump(mode="json"),
        )
        data = res["data"]
        pair = self._tokens.issue_token_pair(
            user_id=data["user"]["id"],
            email=data["user"]["email"],
        )
        return created(
            data=self._auth_payload(data, pair),
            message="Registration successful",
        )

    async def login(self, dto: LoginRequest) -> JSONResponse:
        res, _ = await self._client.request_json(
            method="POST",
            url=f"{self._settings.m2_profile_url}/internal/auth/verify",
            json_body=dto.model_dump(mode="json"),
        )
        data = res["data"]
        pair = self._tokens.issue_token_pair(
            user_id=data["user"]["id"],
            email=data["user"]["email"],
        )
        return ok(
            data=self._auth_payload(data, pair),
            message="Login successful",
        )

    async def google_auth(self, dto: GoogleAuthRequest) -> JSONResponse:
        claims: dict[str, Any]
        expected_aud = self._settings.google_client_id.strip()

        if dto.id_token:
            claims = await self._client.request_external_json(
                method="GET",
                url=self._settings.google_tokeninfo_url,
                params={"id_token": dto.id_token},
            )
            aud = str(claims.get("aud") or claims.get("azp") or "").strip()
            if expected_aud and aud != expected_aud:
                raise UnauthorizedError("Google ID token audience mismatch")
        else:
            assert dto.access_token is not None
            if expected_aud:
                token_meta = await self._client.request_external_json(
                    method="GET",
                    url=self._settings.google_tokeninfo_url,
                    params={"access_token": dto.access_token},
                )
                aud = str(token_meta.get("aud") or token_meta.get("azp") or "").strip()
                if aud != expected_aud:
                    raise UnauthorizedError("Google access token audience mismatch")
            claims = await self._client.request_external_json(
                method="GET",
                url=self._settings.google_userinfo_url,
                headers={"Authorization": f"Bearer {dto.access_token}"},
            )

        email = str(claims.get("email") or "").strip().lower()
        verified_raw = claims.get("email_verified", False)
        is_verified = (
            verified_raw is True
            or str(verified_raw).strip().lower() == "true"
        )
        if not email or not is_verified:
            raise UnauthorizedError("Google account email is missing or unverified")

        display_name = str(claims.get("name") or email.split("@", 1)[0]).strip()[:120]
        res, _ = await self._client.request_json(
            method="POST",
            url=f"{self._settings.m2_profile_url}/internal/auth/oauth",
            json_body={
                "email": email,
                "display_name": display_name or "Builder",
                "provider": "google",
                "goal": dto.goal.value,
            },
        )
        data = res["data"]
        pair = self._tokens.issue_token_pair(
            user_id=data["user"]["id"],
            email=data["user"]["email"],
        )
        debug_log(
            "GATEWAY",
            "GOOGLE_OAUTH",
            "Authenticated user via Google OAuth",
            debug=self._settings.debug,
            user_id=data["user"]["id"],
        )
        return ok(
            data=self._auth_payload(data, pair),
            message="Google authentication successful",
        )

    async def refresh_token(self, dto: RefreshTokenRequest) -> JSONResponse:
        user_id, _email, new_pair = await self._tokens.rotate_refresh_token(dto.refresh_token)
        prof, _ = await self._client.request_json(
            method="GET",
            url=f"{self._settings.m2_profile_url}/internal/profiles/{user_id}",
        )
        return ok(
            data=self._auth_payload(prof["data"], new_pair),
            message="Tokens refreshed and rotated",
        )

    async def logout(self, user: AuthUser, dto: LogoutRequest) -> JSONResponse:
        await self._tokens.revoke_session(access_user=user, refresh_token=dto.refresh_token)
        return ok(data={"revoked": True}, message="Logged out successfully")

    async def get_profile(self, user: AuthUser) -> JSONResponse:
        res, _ = await self._client.request_json(
            method="GET",
            url=f"{self._settings.m2_profile_url}/internal/profiles/{user.user_id}",
        )
        return ok(data=res["data"], message=res.get("message", "Profile fetched"))

    async def update_profile(self, user: AuthUser, dto: ProfileUpdateRequest) -> JSONResponse:
        res, _ = await self._client.request_json(
            method="PUT",
            url=f"{self._settings.m2_profile_url}/internal/profiles/{user.user_id}",
            json_body=dto.model_dump(mode="json"),
        )
        return ok(data=res["data"], message=res.get("message", "Profile updated"))

    async def start_discover(self, user: AuthUser, dto: DiscoverRequest) -> JSONResponse:
        prof, _ = await self._client.request_json(
            method="GET",
            url=f"{self._settings.m2_profile_url}/internal/profiles/{user.user_id}",
        )
        res, hdrs = await self._client.request_json(
            method="POST",
            url=f"{self._settings.m3_orchestrator_url}/internal/discover",
            json_body={
                "user_id": user.user_id,
                "profile_version_id": prof["data"]["profile_version_id"],
                "profile": prof["data"]["profile"],
                **dto.model_dump(mode="json"),
            },
            timeout=900.0,
        )
        return ok(data=res["data"], message="Discover workflow started", headers=hdrs)

    async def start_validate(self, user: AuthUser, dto: ValidateRequest) -> JSONResponse:
        prof, _ = await self._client.request_json(
            method="GET",
            url=f"{self._settings.m2_profile_url}/internal/profiles/{user.user_id}",
        )
        res, hdrs = await self._client.request_json(
            method="POST",
            url=f"{self._settings.m3_orchestrator_url}/internal/validate",
            json_body={
                "user_id": user.user_id,
                "profile_version_id": prof["data"]["profile_version_id"],
                "profile": prof["data"]["profile"],
                **dto.model_dump(mode="json"),
            },
            timeout=300.0,
        )
        return ok(data=res["data"], message="Validate workflow started", headers=hdrs)

    async def get_run(self, user: AuthUser, run_id: str) -> JSONResponse:
        res, hdrs = await self._client.request_json(
            method="GET",
            url=f"{self._settings.m3_orchestrator_url}/internal/runs/{run_id}",
            params={"user_id": user.user_id},
        )
        return ok(data=res["data"], message="Run status fetched", headers=hdrs)

    async def stream_run_events(self, user: AuthUser, run_id: str) -> StreamingResponse:
        # Verify access / inspect initial state first
        res, _ = await self._client.request_json(
            method="GET",
            url=f"{self._settings.m3_orchestrator_url}/internal/runs/{run_id}",
            params={"user_id": user.user_id},
        )
        initial = res["data"]

        async def _event_generator() -> AsyncIterator[str]:
            yield f"event: snapshot\ndata: {json.dumps(initial)}\n\n"
            status = initial.get("status")
            if status in {"completed", "failed", "aborted"}:
                yield f"event: done\ndata: {json.dumps({'run_id': run_id, 'status': status})}\n\n"
                return

            pubsub = self._redis.pubsub()
            channel = f"run:events:{run_id}"
            await pubsub.subscribe(channel)
            try:
                ticks = 0
                while ticks < 360:
                    msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=0.5)
                    if msg and msg.get("data"):
                        raw = msg["data"]
                        yield f"event: progress\ndata: {raw}\n\n"
                        try:
                            parsed = json.loads(raw)
                            if parsed.get("status") in {"completed", "failed", "aborted"}:
                                break
                        except ValueError:
                            pass
                    else:
                        await asyncio.sleep(0.1)
                    ticks += 1
            finally:
                await pubsub.unsubscribe(channel)
                await pubsub.close()

        return StreamingResponse(_event_generator(), media_type="text/event-stream")

    async def answer_clarification(
        self,
        user: AuthUser,
        run_id: str,
        dto: ClarificationAnswerRequest,
    ) -> JSONResponse:
        res, _ = await self._client.request_json(
            method="POST",
            url=f"{self._settings.m3_orchestrator_url}/internal/runs/{run_id}/answer",
            json_body={"user_id": user.user_id, "answers": dto.answers},
            timeout=300.0,
        )
        return ok(data=res["data"], message="Clarification answers submitted")

    async def approve_budget(
        self,
        user: AuthUser,
        run_id: str,
        dto: BudgetApprovalRequest,
    ) -> JSONResponse:
        res, _ = await self._client.request_json(
            method="POST",
            url=f"{self._settings.m3_orchestrator_url}/internal/runs/{run_id}/approve",
            json_body={"user_id": user.user_id, **dto.model_dump(mode="json")},
            timeout=300.0,
        )
        return ok(data=res["data"], message="Approval decision recorded")

    async def challenge_claim(
        self,
        user: AuthUser,
        idea_id: str,
        dto: ChallengeClaimRequest,
    ) -> JSONResponse:
        res, _ = await self._client.request_json(
            method="POST",
            url=f"{self._settings.m3_orchestrator_url}/internal/ideas/{idea_id}/challenge",
            json_body={"user_id": user.user_id, **dto.model_dump(mode="json")},
            timeout=120.0,
        )
        return ok(data=res["data"], message="Claim challenge resolved")

    async def apply_whatif(
        self,
        user: AuthUser,
        idea_id: str,
        dto: WhatIfApplyRequest,
    ) -> JSONResponse:
        res, _ = await self._client.request_json(
            method="POST",
            url=f"{self._settings.m3_orchestrator_url}/internal/ideas/{idea_id}/whatif",
            json_body={"user_id": user.user_id, **dto.model_dump(mode="json")},
            timeout=300.0,
        )
        return ok(data=res["data"], message="What-if version computed")

    async def list_ideas(self, user: AuthUser) -> JSONResponse:
        res, _ = await self._client.request_json(
            method="GET",
            url=f"{self._settings.m2_profile_url}/internal/ideas",
            params={"user_id": user.user_id},
        )
        return ok(data=res["data"], message="Ideas listed")

    async def get_idea_versions(self, user: AuthUser, idea_id: str) -> JSONResponse:
        res, _ = await self._client.request_json(
            method="GET",
            url=f"{self._settings.m2_profile_url}/internal/ideas/{idea_id}/versions",
            params={"user_id": user.user_id},
        )
        return ok(data=res["data"], message="Idea versions listed")

    async def compare_ideas(self, user: AuthUser, idea_a: str, idea_b: str) -> JSONResponse:
        res, _ = await self._client.request_json(
            method="GET",
            url=f"{self._settings.m2_profile_url}/internal/compare",
            params={"user_id": user.user_id, "idea_a": idea_a, "idea_b": idea_b},
        )
        return ok(data=res["data"], message="Ideas compared")

    async def list_niches(self) -> JSONResponse:
        res, _ = await self._client.request_json(
            method="GET",
            url=f"{self._settings.m7_analyst_url}/niches",
        )
        return ok(data=res["data"], message="Niches fetched")

    async def search_kb(self, query: str, source: str | None, niche: str | None) -> JSONResponse:
        res, hdrs = await self._client.request_json(
            method="POST",
            url=f"{self._settings.m6_rag_url}/search",
            json_body={"query": query, "source": source, "niche": niche, "top_k": 10},
        )
        return ok(data=res["data"], message="Knowledge base search results", headers=hdrs)

    async def get_ragops_summary(self) -> JSONResponse:
        res, _ = await self._client.request_json(
            method="GET",
            url=f"{self._settings.m6_rag_url}/ragops/summary",
        )
        return ok(data=res["data"], message="RAGOps summary fetched")

    async def run_ragops_eval(self) -> JSONResponse:
        res, _ = await self._client.request_json(
            method="POST",
            url=f"{self._settings.m6_rag_url}/ragops/eval",
            json_body={"top_k": 5},
            timeout=60.0,
        )
        return ok(data=res["data"], message="RAGOps retrieval evaluation completed")

    async def get_agentops_summary(self) -> JSONResponse:
        res, _ = await self._client.request_json(
            method="GET",
            url=f"{self._settings.m13_agentops_url}/summary",
        )
        return ok(data=res["data"], message="AgenticOps summary fetched")

    async def run_agentops_eval(self) -> JSONResponse:
        res, _ = await self._client.request_json(
            method="POST",
            url=f"{self._settings.m13_agentops_url}/eval/run",
            timeout=120.0,
        )
        return ok(data=res["data"], message="AgenticOps benchmark evaluation completed")

    async def compute_agentops_drift(self) -> JSONResponse:
        res, _ = await self._client.request_json(
            method="POST",
            url=f"{self._settings.m13_agentops_url}/drift/compute",
            timeout=60.0,
        )
        return ok(data=res["data"], message="Drift snapshot computed")

    async def refresh_live_scouts(self) -> JSONResponse:
        scout_res, _ = await self._client.request_json(
            method="POST",
            url=f"{self._settings.m4_scouts_url}/scout",
            json_body={"query": "", "sources": ["hn", "github", "yc"], "limit_per_source": 10},
            timeout=60.0,
        )
        items = scout_res["data"].get("items", [])
        ingest_data: dict[str, Any] = {"added_cards": 0, "deduped": 0, "indexed_chunks": 0}
        if items:
            ing_res, _ = await self._client.request_json(
                method="POST",
                url=f"{self._settings.m6_rag_url}/ingest",
                json_body={"source_platform": "live_manual", "items": items},
                timeout=60.0,
            )
            ingest_data = ing_res["data"]
        await self._client.request_json(
            method="POST",
            url=f"{self._settings.m7_analyst_url}/refresh",
            timeout=60.0,
        )
        drift_res, _ = await self._client.request_json(
            method="POST",
            url=f"{self._settings.m13_agentops_url}/drift/compute",
            timeout=60.0,
        )
        return ok(
            data={
                "scout": {
                    "counts": scout_res["data"].get("counts", {}),
                    "errors": scout_res["data"].get("errors", {}),
                    "total_fetched": scout_res["data"].get("total_fetched", len(items)),
                },
                "ingest": ingest_data,
                "drift": drift_res["data"],
            },
            message="Live scouts ingested and niches refreshed",
        )

    async def get_run_trace(self, run_id: str) -> JSONResponse:
        res, _ = await self._client.request_json(
            method="GET",
            url=f"{self._settings.m13_agentops_url}/runs/{run_id}/trace",
        )
        return ok(data=res["data"], message="Run trace fetched")
