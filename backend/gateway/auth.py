"""Dual JWT (Access + Rotating Blacklisted Refresh) service & FastAPI auth dependencies."""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
import redis.asyncio as aioredis
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.shared.config import BaseServiceSettings, get_settings
from backend.shared.responses import UnauthorizedError

_BEARER = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthUser:
    """Authenticated user identity extracted from a verified Access JWT."""

    user_id: str
    email: str
    token_jti: str = ""
    token_exp: int = 0


@dataclass(frozen=True)
class TokenPair:
    """Short-lived access JWT + longer-lived single-use refresh JWT."""

    access_token: str
    refresh_token: str
    expires_in: int
    refresh_expires_in: int
    family_id: str


class TokenService:
    """Manages short-lived access JWTs, single-use refresh rotation, and Redis blacklists."""

    def __init__(
        self,
        *,
        redis_client: aioredis.Redis,
        settings: BaseServiceSettings | None = None,
    ) -> None:
        self._redis = redis_client
        self._settings = settings or get_settings()

    @staticmethod
    def _access_blacklist_key(jti: str) -> str:
        return f"auth:blacklist:access:{jti}"

    @staticmethod
    def _refresh_blacklist_key(jti: str) -> str:
        return f"auth:blacklist:refresh:{jti}"

    @staticmethod
    def _family_blacklist_key(family_id: str) -> str:
        return f"auth:blacklist:family:{family_id}"

    def _access_ttl_seconds(self) -> int:
        minutes = max(1, int(self._settings.jwt_access_expire_minutes))
        return minutes * 60

    def _refresh_ttl_seconds(self) -> int:
        days = max(1, int(self._settings.jwt_refresh_expire_days))
        return days * 86400

    def issue_token_pair(
        self,
        *,
        user_id: str,
        email: str,
        family_id: str | None = None,
    ) -> TokenPair:
        """Mint an access + refresh JWT pair bound to a rotation family."""
        now = datetime.now(UTC)
        now_ts = int(now.timestamp())
        access_ttl = self._access_ttl_seconds()
        refresh_ttl = self._refresh_ttl_seconds()
        fid = family_id or uuid.uuid4().hex

        access_payload = {
            "sub": user_id,
            "email": email,
            "token_type": "access",
            "jti": uuid.uuid4().hex,
            "iat": now_ts,
            "exp": int((now + timedelta(seconds=access_ttl)).timestamp()),
        }
        refresh_payload = {
            "sub": user_id,
            "email": email,
            "token_type": "refresh",
            "jti": uuid.uuid4().hex,
            "fid": fid,
            "iat": now_ts,
            "exp": int((now + timedelta(seconds=refresh_ttl)).timestamp()),
        }

        secret = self._settings.jwt_secret_key
        alg = self._settings.jwt_algorithm
        return TokenPair(
            access_token=jwt.encode(access_payload, secret, algorithm=alg),
            refresh_token=jwt.encode(refresh_payload, secret, algorithm=alg),
            expires_in=access_ttl,
            refresh_expires_in=refresh_ttl,
            family_id=fid,
        )

    def _decode_jwt(self, token: str, *, verify_exp: bool = True) -> dict[str, Any]:
        try:
            payload = jwt.decode(
                token,
                self._settings.jwt_secret_key,
                algorithms=[self._settings.jwt_algorithm],
                options={"verify_exp": verify_exp},
            )
            if not isinstance(payload, dict):
                raise UnauthorizedError("Malformed authentication token")
            return payload
        except jwt.ExpiredSignatureError as exc:
            raise UnauthorizedError("Authentication token expired") from exc
        except jwt.PyJWTError as exc:
            raise UnauthorizedError("Invalid authentication token") from exc

    async def verify_access_token(self, token: str) -> AuthUser:
        """Verify access JWT signature, expiry, token_type == 'access', and Redis blacklist."""
        payload = self._decode_jwt(token, verify_exp=True)
        if payload.get("token_type") != "access":
            raise UnauthorizedError("Access token required for API authorization")

        user_id = payload.get("sub")
        email = payload.get("email")
        jti = payload.get("jti")
        exp = payload.get("exp")
        if (
            not isinstance(user_id, str)
            or not isinstance(email, str)
            or not isinstance(jti, str)
            or not isinstance(exp, int)
        ):
            raise UnauthorizedError("Malformed access token claims")

        if await self._redis.exists(self._access_blacklist_key(jti)):
            raise UnauthorizedError("Access token has been revoked")

        return AuthUser(user_id=user_id, email=email, token_jti=jti, token_exp=exp)

    async def rotate_refresh_token(self, refresh_token: str) -> tuple[str, str, TokenPair]:
        """Validate, atomically blacklist, and rotate a single-use refresh token."""
        payload = self._decode_jwt(refresh_token, verify_exp=True)
        if payload.get("token_type") != "refresh":
            raise UnauthorizedError("Valid refresh token required")

        user_id = payload.get("sub")
        email = payload.get("email")
        jti = payload.get("jti")
        fid = payload.get("fid")
        exp = payload.get("exp")
        if (
            not isinstance(user_id, str)
            or not isinstance(email, str)
            or not isinstance(jti, str)
            or not isinstance(fid, str)
            or not isinstance(exp, int)
        ):
            raise UnauthorizedError("Malformed refresh token claims")

        if await self._redis.exists(self._family_blacklist_key(fid)):
            raise UnauthorizedError("Refresh token session has been revoked")

        remaining_ttl = max(1, exp - int(time.time()))
        # Atomic one-time claim ensures concurrent duplicate refresh attempts cannot both succeed.
        claimed = await self._redis.set(
            self._refresh_blacklist_key(jti),
            "used",
            ex=remaining_ttl,
            nx=True,
        )
        if not claimed:
            # Refresh token replay detected: revoke the entire session family immediately.
            await self._redis.setex(
                self._family_blacklist_key(fid),
                self._refresh_ttl_seconds(),
                "reuse_detected",
            )
            raise UnauthorizedError("Refresh token has already been used or revoked")

        pair = self.issue_token_pair(user_id=user_id, email=email, family_id=fid)
        return user_id, email, pair

    async def revoke_session(
        self,
        *,
        access_user: AuthUser,
        refresh_token: str | None = None,
    ) -> None:
        """Blacklist the active access token JTI and optional refresh token + family on logout."""
        now_ts = int(time.time())
        if access_user.token_jti:
            access_ttl = max(1, access_user.token_exp - now_ts)
            await self._redis.setex(
                self._access_blacklist_key(access_user.token_jti),
                access_ttl,
                "revoked",
            )

        if refresh_token:
            try:
                rt_payload = self._decode_jwt(refresh_token, verify_exp=False)
            except UnauthorizedError:
                return
            if (
                rt_payload.get("token_type") == "refresh"
                and rt_payload.get("sub") == access_user.user_id
            ):
                rt_jti = rt_payload.get("jti")
                rt_fid = rt_payload.get("fid")
                rt_exp = int(rt_payload.get("exp", now_ts + 60))
                rt_ttl = max(1, rt_exp - now_ts)
                if isinstance(rt_jti, str) and rt_jti:
                    await self._redis.setex(
                        self._refresh_blacklist_key(rt_jti),
                        rt_ttl,
                        "logout",
                    )
                if isinstance(rt_fid, str) and rt_fid:
                    await self._redis.setex(
                        self._family_blacklist_key(rt_fid),
                        self._refresh_ttl_seconds(),
                        "logout",
                    )


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_BEARER),
) -> AuthUser:
    """Resolve authenticated user from GatewayAuthMiddleware or verify Bearer access token."""
    state_user = getattr(request.state, "user", None)
    if isinstance(state_user, AuthUser):
        return state_user

    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("Missing Bearer access token")
    token_svc: TokenService = request.app.state.token_service
    return await token_svc.verify_access_token(credentials.credentials)
