"""
NEXUS API Key Authentication Middleware.

Extracts API key from X-API-Key header or Bearer token,
hashes with SHA-256, compares to User.hashed_api_key in DB,
and caches valid keys in Redis for 5 minutes.

Exempt routes: /api/health, /docs, /openapi.json, /redoc, /api/auth/*
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

import structlog
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import JSONResponse

from core.config import get_settings
from core.redis_client import get_redis

logger = structlog.get_logger(__name__)
settings = get_settings()

# Routes that don't require authentication
EXEMPT_PATHS = {
    "/",
    "/api/health",
    "/docs",
    "/redoc",
    "/openapi.json",
    "/favicon.ico",
}
EXEMPT_PREFIXES = (
    "/api/auth/",
    "/ws/",  # WebSocket has its own auth
)

CACHE_TTL = 300  # 5 minutes


def _hash_key(api_key: str) -> str:
    """SHA-256 hash of an API key for comparison."""
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()


class APIKeyMiddleware(BaseHTTPMiddleware):
    """Starlette middleware for API key authentication.

    Flow:
    1. Check if route is exempt
    2. Extract key from X-API-Key header or Authorization: Bearer <key>
    3. Check Redis cache for valid key
    4. If not cached, check DB
    5. Cache valid key in Redis for 5min
    6. Attach user to request.state.user
    """

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        path = request.url.path

        # ── Exempt routes ─────────────────────────────────────
        if path in EXEMPT_PATHS:
            return await call_next(request)
        for prefix in EXEMPT_PREFIXES:
            if path.startswith(prefix):
                return await call_next(request)

        # ── Extract API key ───────────────────────────────────
        api_key = self._extract_key(request)
        if not api_key:
            return JSONResponse(
                status_code=401,
                content={"error": "Invalid or missing API key"},
            )

        # ── Validate key ──────────────────────────────────────
        user_data = await self._validate_key(api_key)
        if not user_data:
            return JSONResponse(
                status_code=401,
                content={"error": "Invalid or missing API key"},
            )

        # Attach user to request state
        request.state.user = user_data
        return await call_next(request)

    @staticmethod
    def _extract_key(request: Request) -> str | None:
        """Extract API key from X-API-Key header or Bearer token."""
        # Check X-API-Key header first
        api_key = request.headers.get(settings.api_key_header)
        if api_key:
            return api_key

        # Check Authorization: Bearer <key>
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            return auth_header[7:].strip()

        return None

    @staticmethod
    async def _validate_key(api_key: str) -> dict[str, Any] | None:
        """Validate an API key against Redis cache or database.

        Returns user data dict if valid, None otherwise.
        """
        key_hash = _hash_key(api_key)
        cache_key = f"nexus:auth:apikey:{key_hash}"

        # ── Check Redis cache ─────────────────────────────────
        try:
            redis = await get_redis()
            cached = await redis.get(cache_key)
            if cached:
                return json.loads(cached)
        except Exception as exc:
            logger.warning("auth_cache_read_failed", error=str(exc))

        # ── Check database ────────────────────────────────────
        try:
            from sqlalchemy import select
            from core.database import async_session_factory
            from api.models.user import User

            async with async_session_factory() as session:
                result = await session.execute(
                    select(User).where(
                        User.hashed_api_key == key_hash,
                        User.is_active == True,  # noqa: E712
                    )
                )
                user = result.scalar_one_or_none()

                if not user:
                    return None

                user_data = {
                    "id": str(user.id),
                    "email": user.email,
                    "display_name": user.display_name,
                    "is_active": user.is_active,
                }

                # ── Cache in Redis for 5 minutes ──────────────
                try:
                    redis = await get_redis()
                    await redis.set(cache_key, json.dumps(user_data), ex=CACHE_TTL)
                except Exception as exc:
                    logger.warning("auth_cache_write_failed", error=str(exc))

                return user_data

        except Exception as exc:
            logger.error("auth_db_lookup_failed", error=str(exc))
            return None

    @staticmethod
    async def invalidate_key_cache(api_key: str) -> None:
        """Remove a key from the Redis cache (on rotation or revocation)."""
        try:
            redis = await get_redis()
            key_hash = _hash_key(api_key)
            await redis.delete(f"nexus:auth:apikey:{key_hash}")
        except Exception as exc:
            logger.warning("auth_cache_invalidation_failed", error=str(exc))
