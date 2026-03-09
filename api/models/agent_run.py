"""
AgentRun ORM model — records every individual agent execution within a pipeline run.

Each row captures: input, output, token usage, duration, and error state
for a single agent step. This is the primary audit trail for debugging
and cost tracking.
"""

from __future__ import annotations

import uuid
from enum import Enum as PyEnum

from sqlalchemy import (
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from api.models.base import Base


class AgentStatus(str, PyEnum):
    """Lifecycle states for an individual agent execution."""

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    RETRYING = "RETRYING"
    SKIPPED = "SKIPPED"


class AgentRun(Base):
    """Audit record for a single agent execution within a pipeline run."""

    __tablename__ = "agent_runs"

    pipeline_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pipeline_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    agent_name: Mapped[str] = mapped_column(
        String(100), nullable=False, index=True
    )
    status: Mapped[AgentStatus] = mapped_column(
        Enum(AgentStatus, name="agent_status"),
        default=AgentStatus.PENDING,
        server_default=AgentStatus.PENDING.value,
    )
    input_data: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default="{}",
    )
    output_data: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )
    tokens_used: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0"
    )
    duration_ms: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0"
    )
    error_message: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    retry_count: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0"
    )
    quality_score: Mapped[float | None] = mapped_column(
        nullable=True,
        comment="Self-evaluation score (0-1) used for conditional routing",
    )

    # ── Relationships ────────────────────────────────────────
    pipeline_run: Mapped["PipelineRun"] = relationship(  # noqa: F821
        back_populates="agent_runs",
    )

    def __repr__(self) -> str:
        return f"<AgentRun {self.agent_name} [{self.status.value}]>"
