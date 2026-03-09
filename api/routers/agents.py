"""
Agent Router — Agent registry, capability discovery, and runtime stats.

Phase 2: Enhanced with computed stats from AgentRun table
(avg duration, success rate, avg tokens).

Endpoints:
  GET /api/agents/                — List all registered agents with stats
  GET /api/agents/{agent_name}    — Get specific agent details
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select, case

from api.dependencies import AgentRegistryDep, DbSessionDep
from api.models.agent_run import AgentRun, AgentStatus
from api.schemas.agent import AgentCapability, AgentListResponse

router = APIRouter(prefix="/api/agents", tags=["agents"])


async def _compute_agent_stats(
    db: DbSessionDep,
    agent_name: str,
) -> dict:
    """Compute runtime stats for an agent from the AgentRun table."""
    result = await db.execute(
        select(
            func.count(AgentRun.id).label("total_runs"),
            func.avg(AgentRun.duration_ms).label("avg_duration_ms"),
            func.avg(AgentRun.tokens_used).label("avg_tokens"),
            func.sum(
                case(
                    (AgentRun.status == AgentStatus.COMPLETED, 1),
                    else_=0,
                )
            ).label("successful_runs"),
        ).where(AgentRun.agent_name == agent_name)
    )
    row = result.one_or_none()

    if not row or row.total_runs == 0:
        return {
            "total_runs": 0,
            "avg_duration_ms": None,
            "avg_tokens": None,
            "success_rate": None,
        }

    success_rate = (
        (row.successful_runs / row.total_runs) * 100
        if row.total_runs > 0
        else 0
    )

    return {
        "total_runs": row.total_runs,
        "avg_duration_ms": int(row.avg_duration_ms) if row.avg_duration_ms else None,
        "avg_tokens": int(row.avg_tokens) if row.avg_tokens else None,
        "success_rate": round(success_rate, 1),
    }


@router.get(
    "/",
    response_model=AgentListResponse,
    summary="List available agents with capability schemas and runtime stats",
)
async def list_agents(
    registry: AgentRegistryDep,
    db: DbSessionDep,
):
    """Return all registered agents with their capability information
    and computed runtime statistics (avg duration, success rate, tokens).
    """
    agents = []
    for agent in registry.values():
        capability = agent.get_capability()
        stats = await _compute_agent_stats(db, agent.name)

        agents.append(
            AgentCapability(
                **capability,
                avg_duration_ms=stats["avg_duration_ms"],
                avg_tokens=stats["avg_tokens"],
                total_runs=stats["total_runs"],
                success_rate=stats["success_rate"],
            )
        )

    return AgentListResponse(agents=agents, total=len(agents))


@router.get(
    "/{agent_name}",
    response_model=AgentCapability,
    summary="Get specific agent details",
)
async def get_agent(
    agent_name: str,
    registry: AgentRegistryDep,
    db: DbSessionDep,
):
    """Get detailed information about a specific agent."""
    agent = registry.get(agent_name)
    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agent '{agent_name}' not found. "
                   f"Available: {list(registry.keys())}",
        )

    capability = agent.get_capability()
    stats = await _compute_agent_stats(db, agent.name)

    return AgentCapability(
        **capability,
        avg_duration_ms=stats["avg_duration_ms"],
        avg_tokens=stats["avg_tokens"],
        total_runs=stats["total_runs"],
        success_rate=stats["success_rate"],
    )
