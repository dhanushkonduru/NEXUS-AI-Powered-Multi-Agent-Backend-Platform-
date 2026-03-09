"""
NEXUS Cost Router — Token usage and cost analytics endpoints.

Endpoints:
  GET /api/costs/today    → Today's cost summary with agent breakdown
  GET /api/costs/monthly  → Monthly cost with daily breakdown
  GET /api/costs/run/{id} → Per-run cost breakdown
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Query

from api.dependencies import DbSessionDep
from core.cost_tracker import CostTracker

router = APIRouter(prefix="/api/costs", tags=["costs"])


@router.get(
    "/today",
    summary="Today's cost summary",
)
async def get_today_costs(db: DbSessionDep):
    """Get today's total cost, run count, and per-agent breakdown."""
    return await CostTracker.get_today_summary(db)


@router.get(
    "/monthly",
    summary="Monthly cost breakdown",
)
async def get_monthly_costs(
    db: DbSessionDep,
    year: int = Query(default_factory=lambda: datetime.now(timezone.utc).year),
    month: int = Query(default_factory=lambda: datetime.now(timezone.utc).month),
):
    """Get monthly total cost with daily breakdown."""
    return await CostTracker.get_monthly_cost(db, year, month)


@router.get(
    "/run/{run_id}",
    summary="Per-run cost breakdown",
)
async def get_run_costs(run_id: UUID, db: DbSessionDep):
    """Get total cost and per-agent breakdown for a specific pipeline run."""
    return await CostTracker.get_run_cost(db, run_id)
