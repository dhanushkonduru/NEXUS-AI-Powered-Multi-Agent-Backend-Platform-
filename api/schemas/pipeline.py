"""
Pipeline & PipelineRun Pydantic schemas — request/response validation.

Phase 2: Enhanced with template support, detailed run responses,
quality scores, and output previews.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from api.models.pipeline import PipelineStatus


# ── Pipeline Schemas ─────────────────────────────────────────────


class PipelineNodeConfig(BaseModel):
    """Single node (agent step) in a pipeline DAG."""

    agent_name: str = Field(..., description="Registered agent identifier")
    depends_on: list[str] = Field(
        default_factory=list,
        description="List of agent_names this node waits for",
    )
    params: dict[str, Any] = Field(
        default_factory=dict,
        description="Agent-specific parameters",
    )


class PipelineConfigSchema(BaseModel):
    """Full DAG definition for a pipeline."""

    nodes: list[PipelineNodeConfig]
    execution_mode: str = Field(
        default="sequential",
        description="'sequential' or 'parallel'",
    )
    quality_threshold: float = Field(
        default=0.6,
        ge=0.0,
        le=1.0,
        description="Minimum quality score to proceed to next agent",
    )
    max_retries: int = Field(
        default=2,
        ge=0,
        le=5,
        description="Maximum retry attempts per agent",
    )


class PipelineCreate(BaseModel):
    """Request body for creating a new pipeline.

    Can provide either a full config or reference a template_id.
    """

    name: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = None
    config: PipelineConfigSchema | None = None
    template_id: str | None = Field(
        None,
        description="ID of a pipeline template to use (e.g., 'content', 'research_only')",
    )


class PipelineUpdate(BaseModel):
    """Request body for updating a pipeline."""

    name: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = None
    config: PipelineConfigSchema | None = None


class PipelineResponse(BaseModel):
    """Pipeline response with metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None
    config_json: dict[str, Any]
    version: int
    created_by: UUID
    created_at: datetime
    updated_at: datetime


class PipelineTemplateResponse(BaseModel):
    """Pipeline template info."""

    template_id: str
    name: str
    description: str
    agents: list[str]
    execution_mode: str
    quality_threshold: float


# ── Pipeline Run Schemas ─────────────────────────────────────────


class PipelineRunTrigger(BaseModel):
    """Request body for triggering a pipeline run."""

    input_data: dict[str, Any] = Field(
        default_factory=dict,
        description="Input parameters for the run (e.g. topic, target_audience)",
        examples=[{"topic": "The future of AI in healthcare"}],
    )


class AgentRunSummary(BaseModel):
    """Nested agent run info within a pipeline run response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    agent_name: str
    status: str
    input_data: dict[str, Any]
    output_data: dict[str, Any] | None
    tokens_used: int
    duration_ms: int
    error_message: str | None
    retry_count: int
    quality_score: float | None
    created_at: datetime


class AgentRunDetail(BaseModel):
    """Detailed agent run within a pipeline run response (Phase 2)."""

    id: UUID
    agent_name: str
    status: str
    duration_ms: int
    tokens_used: int
    quality_score: float | None
    retry_count: int
    output_preview: str = ""
    error_message: str | None = None
    input_data: dict[str, Any] = {}
    output_data: dict[str, Any] | None = None
    created_at: datetime


class PipelineRunResponse(BaseModel):
    """Full pipeline run status with nested agent results."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pipeline_id: UUID
    status: PipelineStatus
    input_data: dict[str, Any]
    final_output: dict[str, Any] | None
    started_at: datetime | None
    completed_at: datetime | None
    error_message: str | None
    total_tokens_used: int
    total_duration_ms: int
    celery_task_id: str | None
    agent_runs: list[AgentRunSummary] = []
    created_at: datetime
    updated_at: datetime


class PipelineRunDetailResponse(BaseModel):
    """Enhanced pipeline run response with detailed agent info (Phase 2)."""

    id: UUID
    pipeline_id: UUID
    status: PipelineStatus
    input_data: dict[str, Any]
    final_output: dict[str, Any] | None
    started_at: datetime | None
    completed_at: datetime | None
    error_message: str | None
    total_tokens_used: int
    total_duration_ms: int
    celery_task_id: str | None
    agents: list[AgentRunDetail] = []
    created_at: datetime
    updated_at: datetime


class PipelineRunListItem(BaseModel):
    """Lightweight run item for list views."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pipeline_id: UUID
    status: PipelineStatus
    started_at: datetime | None
    completed_at: datetime | None
    total_tokens_used: int
    total_duration_ms: int
    created_at: datetime
