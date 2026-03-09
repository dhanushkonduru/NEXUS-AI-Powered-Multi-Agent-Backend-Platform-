"""
Celery Task Definitions — async tasks executed by workers.

Phase 2: Now uses the LangGraph orchestrator instead of the
simple sequential executor from Phase 1.

Key tasks:
- execute_pipeline_run: Runs a full pipeline via LangGraph orchestrator
- execute_single_agent: Runs a single agent step (for parallel execution)
"""

from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone
from uuid import UUID

import structlog
from sqlalchemy import select

from workers.celery_app import celery_app

logger = structlog.get_logger(__name__)


def _run_async(coro):
    """Run an async coroutine from a sync Celery task.

    Creates a new event loop per task execution — safe because
    Celery workers are process-based, not asyncio-based.
    """
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(
    name="workers.tasks.execute_pipeline_run",
    bind=True,
    max_retries=3,
    default_retry_delay=10,
    acks_late=True,
    queue="pipeline",
)
def execute_pipeline_run(self, run_id: str) -> dict:
    """Execute a full pipeline run using the LangGraph orchestrator.

    This is the main entry point for pipeline execution. It:
    1. Loads the PipelineRun and Pipeline config from DB
    2. Delegates to the LangGraph orchestrator (orchestrator.run_pipeline)
    3. Handles state transitions and error recovery
    4. Aggregates results and finalizes the run

    Phase 2: Now uses LangGraph StateGraph with quality gates,
    conditional edges, and retry logic.
    """
    logger.info("pipeline_run_starting", run_id=run_id, task_id=self.request.id)

    try:
        result = _run_async(_execute_pipeline_v2(run_id))
        logger.info("pipeline_run_completed", run_id=run_id)
        return result
    except Exception as exc:
        logger.error("pipeline_run_failed", run_id=run_id, error=str(exc))
        # Mark run as failed
        _run_async(_mark_run_failed(run_id, str(exc)))
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc)
        raise


async def _execute_pipeline_v2(run_id: str) -> dict:
    """Core pipeline execution logic using LangGraph orchestrator.

    Phase 2 implementation — replaces the simple sequential executor.
    """
    from core.database import async_session_factory
    from core.redis_client import publish_agent_event, AgentEventType
    from api.models.pipeline import PipelineRun, Pipeline, PipelineStatus
    from orchestrator.orchestrator import run_pipeline

    async with async_session_factory() as db:
        # Load the run and pipeline config
        result = await db.execute(
            select(PipelineRun).where(PipelineRun.id == UUID(run_id))
        )
        run = result.scalar_one_or_none()
        if not run:
            raise ValueError(f"PipelineRun {run_id} not found")

        result = await db.execute(
            select(Pipeline).where(Pipeline.id == run.pipeline_id)
        )
        pipeline = result.scalar_one_or_none()
        if not pipeline:
            raise ValueError(f"Pipeline {run.pipeline_id} not found")

        # Mark as running
        run.status = PipelineStatus.RUNNING
        run.started_at = datetime.now(timezone.utc)
        await db.commit()

        # Prepare pipeline config
        config = pipeline.config_json
        topic = run.input_data.get("topic", "Untitled")
        user_id = str(run.input_data.get("user_id", "system"))

        start_time = time.perf_counter()

        try:
            # ── Run the LangGraph orchestrator ───────────────
            final_state = await run_pipeline(
                run_id=run_id,
                topic=topic,
                pipeline_config=config,
                db_session=db,
                user_id=user_id,
            )

            elapsed_ms = int((time.perf_counter() - start_time) * 1000)

            # ── Finalize the run ─────────────────────────────
            agent_outputs = final_state.get("agent_outputs", {})
            quality_scores = final_state.get("quality_scores", {})
            total_tokens = final_state.get("total_tokens", 0)

            run.status = PipelineStatus.COMPLETED
            run.completed_at = datetime.now(timezone.utc)
            run.final_output = {
                "agent_outputs": agent_outputs,
                "quality_scores": quality_scores,
            }
            run.total_tokens_used = total_tokens
            run.total_duration_ms = elapsed_ms
            await db.commit()

            return {
                "run_id": run_id,
                "status": "COMPLETED",
                "total_tokens": total_tokens,
                "duration_ms": elapsed_ms,
                "quality_scores": quality_scores,
                "agents": list(agent_outputs.keys()),
            }

        except Exception as exc:
            elapsed_ms = int((time.perf_counter() - start_time) * 1000)

            run.status = PipelineStatus.FAILED
            run.completed_at = datetime.now(timezone.utc)
            run.error_message = str(exc)
            run.total_duration_ms = elapsed_ms
            await db.commit()

            raise


async def _mark_run_failed(run_id: str, error: str) -> None:
    """Mark a pipeline run as failed in the database."""
    from core.database import async_session_factory
    from core.redis_client import publish_agent_event, AgentEventType
    from api.models.pipeline import PipelineRun, PipelineStatus

    async with async_session_factory() as db:
        result = await db.execute(
            select(PipelineRun).where(PipelineRun.id == UUID(run_id))
        )
        run = result.scalar_one_or_none()
        if run:
            run.status = PipelineStatus.FAILED
            run.completed_at = datetime.now(timezone.utc)
            run.error_message = error
            await db.commit()

        await publish_agent_event(
            run_id=run_id,
            agent_name="orchestrator",
            event_type=AgentEventType.ERROR,
            data={"error": error},
        )


@celery_app.task(
    name="workers.tasks.execute_single_agent",
    bind=True,
    max_retries=3,
    default_retry_delay=5,
    acks_late=True,
    queue="agents",
)
def execute_single_agent(
    self,
    run_id: str,
    pipeline_run_id: str,
    agent_name: str,
    input_data: dict,
) -> dict:
    """Execute a single agent step (used by the orchestrator for parallel execution)."""
    logger.info(
        "single_agent_starting",
        run_id=run_id,
        agent=agent_name,
    )

    try:
        result = _run_async(
            _execute_agent(run_id, pipeline_run_id, agent_name, input_data)
        )
        return result
    except Exception as exc:
        logger.error("single_agent_failed", agent=agent_name, error=str(exc))
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc)
        raise


async def _execute_agent(
    run_id: str,
    pipeline_run_id: str,
    agent_name: str,
    input_data: dict,
) -> dict:
    """Execute a single agent with its own DB session."""
    from core.database import async_session_factory
    from api.dependencies import get_agent_registry

    registry = get_agent_registry()
    agent = registry.get(agent_name)
    if not agent:
        raise ValueError(f"Agent '{agent_name}' not found")

    async with async_session_factory() as db:
        output = await agent.run(
            input_data=input_data,
            run_id=UUID(run_id),
            pipeline_run_id=UUID(pipeline_run_id),
            db_session=db,
        )
        await db.commit()
        return output
