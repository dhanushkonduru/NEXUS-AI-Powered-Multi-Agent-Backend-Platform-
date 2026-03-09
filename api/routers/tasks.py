"""
Task Router — Task management for individual agent executions.

Phase 2: Implemented with ability to list, view, and cancel tasks.

Endpoints:
  GET    /api/tasks/        — List recent tasks
  GET    /api/tasks/{id}    — Get task details
  DELETE /api/tasks/{id}    — Cancel a running task
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload

from api.dependencies import DbSessionDep
from api.models.agent_run import AgentRun, AgentStatus
from api.models.pipeline import PipelineRun, PipelineStatus

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.get("/", summary="List recent agent tasks")
async def list_tasks(
    db: DbSessionDep,
    agent_name: str | None = Query(None),
    status_filter: str | None = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """List individual agent task executions with optional filters."""
    query = select(AgentRun).order_by(AgentRun.created_at.desc())

    if agent_name:
        query = query.where(AgentRun.agent_name == agent_name)
    if status_filter:
        try:
            status_enum = AgentStatus(status_filter.upper())
            query = query.where(AgentRun.status == status_enum)
        except ValueError:
            pass

    offset = (page - 1) * page_size
    query = query.offset(offset).limit(page_size)

    result = await db.execute(query)
    tasks = result.scalars().all()

    return {
        "tasks": [
            {
                "id": str(t.id),
                "agent_name": t.agent_name,
                "status": t.status.value if hasattr(t.status, "value") else str(t.status),
                "pipeline_run_id": str(t.pipeline_run_id),
                "tokens_used": t.tokens_used,
                "duration_ms": t.duration_ms,
                "quality_score": t.quality_score,
                "retry_count": t.retry_count,
                "error_message": t.error_message,
                "created_at": t.created_at.isoformat(),
            }
            for t in tasks
        ],
        "page": page,
        "page_size": page_size,
    }


@router.get("/{task_id}", summary="Get task details")
async def get_task(
    task_id: UUID,
    db: DbSessionDep,
):
    """Get detailed information about a specific agent task."""
    result = await db.execute(
        select(AgentRun).where(AgentRun.id == task_id)
    )
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task {task_id} not found",
        )

    return {
        "id": str(task.id),
        "agent_name": task.agent_name,
        "status": task.status.value if hasattr(task.status, "value") else str(task.status),
        "pipeline_run_id": str(task.pipeline_run_id),
        "input_data": task.input_data,
        "output_data": task.output_data,
        "tokens_used": task.tokens_used,
        "duration_ms": task.duration_ms,
        "quality_score": task.quality_score,
        "retry_count": task.retry_count,
        "error_message": task.error_message,
        "created_at": task.created_at.isoformat(),
        "updated_at": task.updated_at.isoformat(),
    }


@router.delete("/{task_id}", summary="Cancel a running task")
async def cancel_task(
    task_id: UUID,
    db: DbSessionDep,
):
    """Cancel a running agent task.

    Note: This only updates the database status. The actual Celery
    task may still be running — full cancellation requires Celery
    task revocation which is handled separately.
    """
    result = await db.execute(
        select(AgentRun).where(AgentRun.id == task_id)
    )
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task {task_id} not found",
        )

    if task.status not in (AgentStatus.PENDING, AgentStatus.RUNNING):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Task is already {task.status.value}, cannot cancel.",
        )

    task.status = AgentStatus.SKIPPED
    task.error_message = "Cancelled by user"
    await db.flush()

    return {
        "id": str(task.id),
        "status": "SKIPPED",
        "message": "Task cancelled successfully",
    }


@router.get("/stats/summary", summary="Get task stats summary")
async def task_stats(db: DbSessionDep):
    """Get aggregated task statistics."""
    result = await db.execute(
        select(
            func.count(AgentRun.id).label("total"),
            func.sum(AgentRun.tokens_used).label("total_tokens"),
            func.avg(AgentRun.duration_ms).label("avg_duration"),
            func.sum(AgentRun.duration_ms).label("total_duration"),
        )
    )
    row = result.one()

    # Status breakdown
    status_result = await db.execute(
        select(
            AgentRun.status,
            func.count(AgentRun.id).label("count"),
        ).group_by(AgentRun.status)
    )
    status_breakdown = {
        r.status.value if hasattr(r.status, "value") else str(r.status): r.count
        for r in status_result.all()
    }

    # Per-agent breakdown
    agent_result = await db.execute(
        select(
            AgentRun.agent_name,
            func.count(AgentRun.id).label("count"),
            func.avg(AgentRun.duration_ms).label("avg_duration"),
            func.avg(AgentRun.tokens_used).label("avg_tokens"),
        ).group_by(AgentRun.agent_name)
    )
    agent_breakdown = {
        r.agent_name: {
            "count": r.count,
            "avg_duration_ms": int(r.avg_duration) if r.avg_duration else 0,
            "avg_tokens": int(r.avg_tokens) if r.avg_tokens else 0,
        }
        for r in agent_result.all()
    }

    return {
        "total_tasks": row.total or 0,
        "total_tokens": row.total_tokens or 0,
        "avg_duration_ms": int(row.avg_duration) if row.avg_duration else 0,
        "total_duration_ms": row.total_duration or 0,
        "status_breakdown": status_breakdown,
        "agent_breakdown": agent_breakdown,
    }
