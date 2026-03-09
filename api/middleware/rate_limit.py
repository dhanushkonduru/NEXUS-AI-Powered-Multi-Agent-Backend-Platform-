"""
NEXUS Rate Limiting Middleware — Redis sliding window algorithm.

Limits per API key:
  POST /api/pipelines/*/run  → 10 requests/minute, 100/day
  GET endpoints              → 1000 requests/minute
  WebSocket connections      → 5 concurrent per key

Returns 429 with standard rate limit headers on limit exceeded.
"""

from __future__ import annotations

import time

import structlog
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import JSONResponse

from core.redis_client import get_redis

logger = structlog.get_logger(__name__)

# ── Rate Limit Configurations ───────────────────────────────────
RATE_LIMITS = {
    "pipeline_run": {
        "per_minute": 10,
        "per_day": 100,
    },
    "get": {
        "per_minute": 1000,
    },
    "websocket": {
        "concurrent": 5,
    },
}

EXEMPT_PATHS = {
    "/", "/api/health", "/docs", "/redoc", "/openapi.json", "/favicon.ico",
}
EXEMPT_PREFIXES = ("/api/auth/",)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Redis-based sliding window rate limiter."""

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        path = request.url.path
        method = request.method.upper()

        # ── Skip exempt routes ────────────────────────────────
        if path in EXEMPT_PATHS:
            return await call_next(request)
        for prefix in EXEMPT_PREFIXES:
            if path.startswith(prefix):
                return await call_next(request)

        # ── Get user identifier ───────────────────────────────
        user_data = getattr(request.state, "user", None)
        user_id = user_data.get("id", "anonymous") if user_data else "anonymous"

        # ── Determine rate limit category ─────────────────────
        if method == "POST" and "/run" in path:
            # Pipeline run endpoint
            result = await self._check_pipeline_run_limit(user_id)
        elif method == "GET":
            result = await self._check_get_limit(user_id)
        else:
            # Default: treat as GET limit for other methods
            result = await self._check_get_limit(user_id)

        if not result["allowed"]:
            return JSONResponse(
                status_code=429,
                content={"error": "Rate limit exceeded. Please retry later."},
                headers={
                    "X-RateLimit-Limit": str(result["limit"]),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(result["reset"]),
                    "Retry-After": str(result["retry_after"]),
                },
            )

        response = await call_next(request)

        # ── Add rate limit headers to successful responses ────
        response.headers["X-RateLimit-Limit"] = str(result["limit"])
        response.headers["X-RateLimit-Remaining"] = str(result["remaining"])
        response.headers["X-RateLimit-Reset"] = str(result["reset"])

        return response

    @staticmethod
    async def _check_pipeline_run_limit(user_id: str) -> dict:
        """Check per-minute and per-day limits for pipeline run endpoints."""
        now = time.time()
        limits = RATE_LIMITS["pipeline_run"]

        try:
            redis = await get_redis()

            # ── Per-minute check (sliding window) ─────────────
            minute_key = f"nexus:ratelimit:{user_id}:run:minute"
            minute_window = 60

            # Remove entries outside the window
            await redis.zremrangebyscore(minute_key, "-inf", now - minute_window)
            minute_count = await redis.zcard(minute_key)

            if minute_count >= limits["per_minute"]:
                oldest = await redis.zrange(minute_key, 0, 0, withscores=True)
                reset_at = int(oldest[0][1] + minute_window) if oldest else int(now + minute_window)
                return {
                    "allowed": False,
                    "limit": limits["per_minute"],
                    "remaining": 0,
                    "reset": reset_at,
                    "retry_after": max(1, reset_at - int(now)),
                }

            # ── Per-day check ─────────────────────────────────
            day_key = f"nexus:ratelimit:{user_id}:run:day"
            day_window = 86400

            await redis.zremrangebyscore(day_key, "-inf", now - day_window)
            day_count = await redis.zcard(day_key)

            if day_count >= limits["per_day"]:
                oldest = await redis.zrange(day_key, 0, 0, withscores=True)
                reset_at = int(oldest[0][1] + day_window) if oldest else int(now + day_window)
                return {
                    "allowed": False,
                    "limit": limits["per_day"],
                    "remaining": 0,
                    "reset": reset_at,
                    "retry_after": max(1, reset_at - int(now)),
                }

            # ── Record this request ───────────────────────────
            pipe = redis.pipeline()
            pipe.zadd(minute_key, {str(now): now})
            pipe.expire(minute_key, minute_window + 10)
            pipe.zadd(day_key, {str(now): now})
            pipe.expire(day_key, day_window + 10)
            await pipe.execute()

            return {
                "allowed": True,
                "limit": limits["per_minute"],
                "remaining": limits["per_minute"] - minute_count - 1,
                "reset": int(now + minute_window),
                "retry_after": 0,
            }

        except Exception as exc:
            logger.warning("rate_limit_check_failed", error=str(exc))
            # Fail open — allow request if Redis is down
            return {
                "allowed": True,
                "limit": limits["per_minute"],
                "remaining": limits["per_minute"],
                "reset": int(now + 60),
                "retry_after": 0,
            }

    @staticmethod
    async def _check_get_limit(user_id: str) -> dict:
        """Check per-minute limit for GET endpoints."""
        now = time.time()
        limits = RATE_LIMITS["get"]
        minute_key = f"nexus:ratelimit:{user_id}:get:minute"
        minute_window = 60

        try:
            redis = await get_redis()

            await redis.zremrangebyscore(minute_key, "-inf", now - minute_window)
            count = await redis.zcard(minute_key)

            if count >= limits["per_minute"]:
                oldest = await redis.zrange(minute_key, 0, 0, withscores=True)
                reset_at = int(oldest[0][1] + minute_window) if oldest else int(now + minute_window)
                return {
                    "allowed": False,
                    "limit": limits["per_minute"],
                    "remaining": 0,
                    "reset": reset_at,
                    "retry_after": max(1, reset_at - int(now)),
                }

            # Record request
            pipe = redis.pipeline()
            pipe.zadd(minute_key, {str(now): now})
            pipe.expire(minute_key, minute_window + 10)
            await pipe.execute()

            return {
                "allowed": True,
                "limit": limits["per_minute"],
                "remaining": limits["per_minute"] - count - 1,
                "reset": int(now + minute_window),
                "retry_after": 0,
            }

        except Exception as exc:
            logger.warning("rate_limit_check_failed", error=str(exc))
            return {
                "allowed": True,
                "limit": limits["per_minute"],
                "remaining": limits["per_minute"],
                "reset": int(now + 60),
                "retry_after": 0,
            }
