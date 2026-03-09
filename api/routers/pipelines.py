"""
Pipeline Router — Create, list, trigger, and monitor pipelines and runs.

Phase 2: Enhanced with pipeline config templates, agent stats in run
responses, and the /runs/{run_id}/events SSE endpoint.

Endpoints:
  POST   /api/pipelines/           — Create a pipeline config
  GET    /api/pipelines/           — List all pipelines
  GET    /api/pipelines/{id}       — Get pipeline details
  POST   /api/pipelines/{id}/run   — Trigger an async pipeline run
  GET    /api/runs/{run_id}        — Get full run status + agent results
  GET    /api/runs/                — List recent runs
  GET    /api/pipelines/templates  — List available pipeline templates
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from api.dependencies import AgentRegistryDep, CurrentUserDep, DbSessionDep
from api.models.pipeline import Pipeline, PipelineRun, PipelineStatus
from api.models.agent_run import AgentRun
from api.schemas.pipeline import (
    PipelineCreate,
    PipelineRunDetailResponse,
    PipelineRunListItem,
    PipelineRunResponse,
    PipelineRunTrigger,
    PipelineResponse,
    PipelineTemplateResponse,
)
from orchestrator.pipeline_config import (
    PIPELINE_TEMPLATES,
    validate_pipeline_config,
)

router = APIRouter(prefix="/api", tags=["pipelines"])


# ── Pipeline Templates ───────────────────────────────────────────


@router.get(
    "/pipelines/templates",
    response_model=list[PipelineTemplateResponse],
    summary="List available pipeline templates",
)
async def list_templates():
    """Return pre-built pipeline templates that can be used as starting points."""
    templates = []
    for key, config in PIPELINE_TEMPLATES.items():
        templates.append(
            PipelineTemplateResponse(
                template_id=key,
                name=config.name,
                description=config.description,
                agents=config.agents,
                execution_mode=config.execution_mode,
                quality_threshold=config.quality_threshold,
            )
        )
    return templates


# ── Pipeline CRUD ────────────────────────────────────────────────


@router.post(
    "/pipelines/",
    response_model=PipelineResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new pipeline configuration",
)
async def create_pipeline(
    payload: PipelineCreate,
    db: DbSessionDep,
    user: CurrentUserDep,
):
    """Create a reusable pipeline configuration (DAG of agent steps).

    Can provide either a full config or reference a template_id.
    """
    # Build config from template or from provided config
    if payload.template_id and payload.template_id in PIPELINE_TEMPLATES:
        template = PIPELINE_TEMPLATES[payload.template_id]
        config_dict = template.model_dump()
        config_dict["name"] = payload.name or template.name
        if payload.description:
            config_dict["description"] = payload.description
    elif payload.config:
        config_dict = payload.config.model_dump()
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either 'config' or 'template_id' must be provided.",
        )

    # Validate the pipeline config
    errors = validate_pipeline_config(config_dict)
    if errors:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid pipeline config: {'; '.join(errors)}",
        )

    pipeline = Pipeline(
        id=uuid4(),
        name=payload.name or config_dict.get("name", "Untitled Pipeline"),
        description=payload.description or config_dict.get("description", ""),
        config_json=config_dict,
        created_by=user.id if user else uuid4(),  # Dev mode fallback
    )
    db.add(pipeline)
    await db.flush()
    await db.refresh(pipeline)
    return pipeline


@router.get(
    "/pipelines/",
    response_model=list[PipelineResponse],
    summary="List all pipelines",
)
async def list_pipelines(
    db: DbSessionDep,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """List all pipeline configurations with pagination."""
    offset = (page - 1) * page_size
    result = await db.execute(
        select(Pipeline)
        .order_by(Pipeline.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    return result.scalars().all()


@router.get(
    "/pipelines/{pipeline_id}",
    response_model=PipelineResponse,
    summary="Get pipeline details",
)
async def get_pipeline(
    pipeline_id: UUID,
    db: DbSessionDep,
):
    """Get a specific pipeline configuration by ID."""
    result = await db.execute(
        select(Pipeline).where(Pipeline.id == pipeline_id)
    )
    pipeline = result.scalar_one_or_none()
    if not pipeline:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Pipeline {pipeline_id} not found",
        )
    return pipeline


# ── Pipeline Runs ────────────────────────────────────────────────


@router.post(
    "/pipelines/{pipeline_id}/run",
    response_model=PipelineRunResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Trigger an async pipeline run",
)
async def trigger_pipeline_run(
    pipeline_id: UUID,
    payload: PipelineRunTrigger,
    db: DbSessionDep,
    registry: AgentRegistryDep,
):
    """Trigger an asynchronous pipeline execution.

    Returns immediately with a run ID. The pipeline executes
    in a Celery background task using the LangGraph orchestrator.

    Monitor progress via:
    - GET /api/runs/{run_id}
    - GET /api/runs/{run_id}/stream (SSE)
    - WS  /ws/runs/{run_id}
    """
    # Verify pipeline exists
    result = await db.execute(
        select(Pipeline).where(Pipeline.id == pipeline_id)
    )
    pipeline = result.scalar_one_or_none()
    if not pipeline:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Pipeline {pipeline_id} not found",
        )

    # Validate all agents in the pipeline config exist
    config = pipeline.config_json
    nodes = config.get("nodes", [])
    for node in nodes:
        agent_name = node.get("agent_name") if isinstance(node, dict) else node
        if agent_name not in registry:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown agent '{agent_name}' in pipeline config. "
                       f"Available: {list(registry.keys())}",
            )

    # Create the run record
    run = PipelineRun(
        id=uuid4(),
        pipeline_id=pipeline_id,
        status=PipelineStatus.PENDING,
        input_data=payload.input_data,
    )
    db.add(run)
    await db.flush()

    # Dispatch to Celery
    try:
        from workers.tasks import execute_pipeline_run

        task = execute_pipeline_run.delay(str(run.id))
        run.celery_task_id = task.id
        await db.flush()
    except Exception as exc:
        # If Celery is unavailable, still return the run (can be retried)
        run.error_message = f"Failed to dispatch to worker: {exc}"
        await db.flush()

    await db.refresh(run)
    return run


@router.get(
    "/runs/{run_id}",
    response_model=PipelineRunDetailResponse,
    summary="Get full run status with agent results",
)
async def get_run(
    run_id: UUID,
    db: DbSessionDep,
):
    """Get complete status of a pipeline run including all agent results.

    Phase 2: Enhanced response with quality scores, output previews,
    and duration for each agent.
    """
    result = await db.execute(
        select(PipelineRun)
        .where(PipelineRun.id == run_id)
        .options(selectinload(PipelineRun.agent_runs))
    )
    run = result.scalar_one_or_none()
    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Run {run_id} not found",
        )

    # Build enhanced response
    agents_detail = []
    for ar in (run.agent_runs or []):
        output_preview = ""
        if ar.output_data:
            output_preview = str(ar.output_data)[:200]

        agents_detail.append({
            "id": ar.id,
            "agent_name": ar.agent_name,
            "status": ar.status.value if hasattr(ar.status, "value") else str(ar.status),
            "duration_ms": ar.duration_ms,
            "tokens_used": ar.tokens_used,
            "quality_score": ar.quality_score,
            "retry_count": ar.retry_count,
            "output_preview": output_preview,
            "error_message": ar.error_message,
            "input_data": ar.input_data,
            "output_data": ar.output_data,
            "created_at": ar.created_at,
        })

    return PipelineRunDetailResponse(
        id=run.id,
        pipeline_id=run.pipeline_id,
        status=run.status,
        input_data=run.input_data,
        final_output=run.final_output,
        started_at=run.started_at,
        completed_at=run.completed_at,
        error_message=run.error_message,
        total_tokens_used=run.total_tokens_used,
        total_duration_ms=run.total_duration_ms,
        celery_task_id=run.celery_task_id,
        agents=agents_detail,
        created_at=run.created_at,
        updated_at=run.updated_at,
    )


@router.get(
    "/runs/",
    response_model=list[PipelineRunListItem],
    summary="List recent pipeline runs",
)
async def list_runs(
    db: DbSessionDep,
    pipeline_id: UUID | None = Query(None),
    status_filter: PipelineStatus | None = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """List pipeline runs with optional filters."""
    query = select(PipelineRun).order_by(PipelineRun.created_at.desc())

    if pipeline_id:
        query = query.where(PipelineRun.pipeline_id == pipeline_id)
    if status_filter:
        query = query.where(PipelineRun.status == status_filter)

    offset = (page - 1) * page_size
    query = query.offset(offset).limit(page_size)

    result = await db.execute(query)
    return result.scalars().all()
