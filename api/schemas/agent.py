"""
Agent Pydantic schemas — agent registry, capability discovery, and events.

Phase 2: Enhanced with runtime stats (total_runs, success_rate).
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class AgentCapability(BaseModel):
    """Describes what an agent can do, accepts, and its runtime stats."""

    name: str = Field(..., description="Unique agent identifier")
    display_name: str = Field(..., description="Human-readable name")
    description: str = Field(..., description="What this agent does")
    version: str = Field(default="1.0.0", description="Agent version")
    input_schema: dict[str, Any] = Field(
        default_factory=dict,
        description="JSON Schema of expected input",
    )
    output_schema: dict[str, Any] = Field(
        default_factory=dict,
        description="JSON Schema of produced output",
    )
    tools: list[str] = Field(
        default_factory=list,
        description="External tools this agent can invoke",
    )
    supported_models: list[str] = Field(
        default_factory=list,
        description="LLM models this agent can use",
    )

    # Runtime stats (computed from AgentRun table)
    avg_duration_ms: int | None = Field(
        None, description="Average execution time in milliseconds"
    )
    avg_tokens: int | None = Field(
        None, description="Average token consumption per run"
    )
    total_runs: int = Field(
        default=0, description="Total number of runs"
    )
    success_rate: float | None = Field(
        None, description="Success rate as a percentage (0-100)"
    )


class AgentListResponse(BaseModel):
    """Response for the agent registry endpoint."""

    agents: list[AgentCapability]
    total: int


class AgentEventPayload(BaseModel):
    """Real-time event payload emitted via Pub/Sub / SSE / WebSocket."""

    agent: str
    event: str  # START, PROGRESS, COMPLETE, ERROR, RETRY
    data: dict[str, Any] = {}
    timestamp: str
