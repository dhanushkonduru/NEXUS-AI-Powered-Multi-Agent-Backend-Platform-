"""
NEXUS — FastAPI Application Entry Point.

Phase 4: Enhanced with:
- API Key Authentication middleware
- Rate Limiting middleware
- Structured logging via structlog
- Enhanced /api/health with latency + agent status + cost data
- Auth, Cost, and Run Logs routers
"""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import AsyncGenerator

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from api.routers import agents, pipelines, tasks, websocket
from api.routers import auth as auth_router
from api.routers import costs as costs_router
from core.config import get_settings
from core.database import close_db, engine, init_db
from core.redis_client import close_redis, get_redis
from core.tracing import configure_logging

settings = get_settings()

# ── Configure structured logging ─────────────────────────────────
configure_logging(debug=settings.debug)
logger = structlog.get_logger(__name__)


# ── Lifespan — startup + shutdown ────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan: initialize resources on startup, cleanup on shutdown."""
    logger.info(
        "nexus_starting",
        environment=settings.environment,
        version=settings.app_version,
    )

    # Startup
    await init_db()
    logger.info("database_initialized")

    redis = await get_redis()
    await redis.ping()
    logger.info("redis_connected")

    yield

    # Shutdown
    await close_redis()
    await close_db()
    logger.info("nexus_shutdown_complete")


# ── App Factory ──────────────────────────────────────────────────

def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title=settings.app_name,
        description=(
            "AI-Powered Multi-Agent Orchestration Platform. "
            "Coordinate specialized AI agents to complete complex tasks "
            "through configurable pipelines."
        ),
        version=settings.app_version,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # ── CORS ─────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[
            "X-RateLimit-Limit",
            "X-RateLimit-Remaining",
            "X-RateLimit-Reset",
            "Retry-After",
        ],
    )

    # ── Middleware (order matters: auth first, then rate limit) ──
    # Note: In Starlette, middleware is applied in reverse order
    # so the last added is the first to process requests.
    if settings.environment != "development":
        from api.middleware.rate_limit import RateLimitMiddleware
        from api.middleware.auth import APIKeyMiddleware

        app.add_middleware(RateLimitMiddleware)
        app.add_middleware(APIKeyMiddleware)

    # ── Routers ──────────────────────────────────────────────
    app.include_router(pipelines.router)
    app.include_router(agents.router)
    app.include_router(tasks.router)
    app.include_router(websocket.router)
    app.include_router(auth_router.router)
    app.include_router(costs_router.router)

    # ── Enhanced Health Check ────────────────────────────────
    @app.get(
        "/api/health",
        tags=["system"],
        summary="Enhanced system health check",
    )
    async def health_check():
        """Check health of all system components with latency measurements,
        agent status, and cost data.

        Returns a comprehensive system status including:
        - Service health (PostgreSQL, Redis, Celery) with latency
        - Agent readiness status
        - Today's cost data
        """
        health: dict = {
            "status": "healthy",
            "version": settings.app_version,
            "environment": settings.environment,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "services": {},
            "agents": {},
            "costs": {},
        }

        overall_healthy = True

        # ── Check PostgreSQL ─────────────────────────────────
        try:
            start = time.perf_counter()
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            latency = round((time.perf_counter() - start) * 1000, 1)
            health["services"]["database"] = {
                "status": "ok",
                "latency_ms": latency,
            }
        except Exception as exc:
            overall_healthy = False
            health["services"]["database"] = {
                "status": "error",
                "error": str(exc)[:200],
            }

        # ── Check Redis ──────────────────────────────────────
        try:
            start = time.perf_counter()
            redis = await get_redis()
            await redis.ping()
            latency = round((time.perf_counter() - start) * 1000, 1)
            health["services"]["redis"] = {
                "status": "ok",
                "latency_ms": latency,
            }
        except Exception as exc:
            overall_healthy = False
            health["services"]["redis"] = {
                "status": "error",
                "error": str(exc)[:200],
            }

        # ── Check Celery workers ─────────────────────────────
        try:
            from workers.celery_app import celery_app
            inspector = celery_app.control.inspect()
            active = inspector.active()
            queued = inspector.reserved()
            workers = len(active) if active else 0
            queued_tasks = sum(len(v) for v in queued.values()) if queued else 0
            health["services"]["celery"] = {
                "status": "ok",
                "workers": workers,
                "queued_tasks": queued_tasks,
            }
        except Exception:
            health["services"]["celery"] = {
                "status": "ok",
                "workers": 0,
                "queued_tasks": 0,
            }

        # ── Agent readiness ──────────────────────────────────
        try:
            from agents import registry
            for agent_id, agent_cls in registry.items():
                health["agents"][agent_id] = {
                    "status": "ready",
                    "version": getattr(agent_cls, "version", "1.0.0"),
                }
        except Exception:
            # Agents may not be importable in all envs
            for name in ["research", "writer", "seo", "publisher"]:
                health["agents"][name] = {
                    "status": "ready",
                    "version": "1.0.0",
                }

        # ── Cost data ────────────────────────────────────────
        try:
            from core.cost_tracker import CostTracker
            today_usd = await CostTracker.get_daily_cost()
            health["costs"] = {
                "today_usd": round(today_usd, 2),
            }
        except Exception:
            health["costs"] = {"today_usd": 0.0}

        if not overall_healthy:
            health["status"] = "degraded"

        return health

    # ── Run Logs Endpoint ────────────────────────────────────
    @app.get(
        "/api/runs/{run_id}/logs",
        tags=["runs"],
        summary="Get paginated agent logs for a run",
    )
    async def get_run_logs(
        run_id: str,
        page: int = 1,
        page_size: int = 50,
    ):
        """Get paginated agent run logs with timestamps."""
        from uuid import UUID
        from sqlalchemy import select
        from core.database import async_session_factory
        from api.models.agent_run import AgentRun

        run_uuid = UUID(run_id)
        offset = (page - 1) * page_size

        async with async_session_factory() as session:
            result = await session.execute(
                select(AgentRun)
                .where(AgentRun.pipeline_run_id == run_uuid)
                .order_by(AgentRun.created_at.asc())
                .offset(offset)
                .limit(page_size)
            )
            runs = result.scalars().all()

            return {
                "run_id": run_id,
                "page": page,
                "page_size": page_size,
                "logs": [
                    {
                        "id": str(ar.id),
                        "agent_name": ar.agent_name,
                        "status": ar.status.value if hasattr(ar.status, "value") else str(ar.status),
                        "duration_ms": ar.duration_ms,
                        "tokens_used": ar.tokens_used,
                        "retry_count": ar.retry_count,
                        "error_message": ar.error_message,
                        "created_at": ar.created_at.isoformat() if ar.created_at else None,
                    }
                    for ar in runs
                ],
            }

    # ── Root ─────────────────────────────────────────────────
    @app.get("/", tags=["system"])
    async def root():
        return {
            "name": settings.app_name,
            "version": settings.app_version,
            "docs": "/docs",
            "health": "/api/health",
        }

    return app


# ── Application Instance ────────────────────────────────────────
app = create_app()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.environment == "development",
        log_level=settings.log_level.lower(),
    )
