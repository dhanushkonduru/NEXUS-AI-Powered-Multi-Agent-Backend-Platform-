"""
Pipeline & PipelineRun ORM models.

- Pipeline: reusable pipeline configuration (DAG of agents)
- PipelineRun: a single execution of a pipeline with full status tracking
"""

from __future__ import annotations

import uuid
from datetime import datetime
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


class PipelineStatus(str, PyEnum):
    """Lifecycle states for a pipeline run."""

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class Pipeline(Base):
    """Reusable pipeline template — defines a DAG of agent steps."""

    __tablename__ = "pipelines"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    config_json: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default="{}",
        comment="DAG definition: nodes, edges, parallel groups",
    )
    version: Mapped[int] = mapped_column(
        Integer, default=1, server_default="1"
    )

    # ── Owner ────────────────────────────────────────────────
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    # ── Relationships ────────────────────────────────────────
    created_by_user: Mapped["User"] = relationship(  # noqa: F821
        back_populates="pipelines",
    )
    runs: Mapped[list["PipelineRun"]] = relationship(
        back_populates="pipeline",
        lazy="selectin",
        order_by="PipelineRun.created_at.desc()",
    )

    def __repr__(self) -> str:
        return f"<Pipeline {self.name} v{self.version}>"


class PipelineRun(Base):
    """Single execution instance of a Pipeline."""

    __tablename__ = "pipeline_runs"

    pipeline_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pipelines.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[PipelineStatus] = mapped_column(
        Enum(PipelineStatus, name="pipeline_status"),
        default=PipelineStatus.PENDING,
        server_default=PipelineStatus.PENDING.value,
        index=True,
    )
    input_data: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default="{}",
        comment="User-supplied input for this run (e.g. topic, params)",
    )
    final_output: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Aggregated output after all agents complete",
    )
    started_at: Mapped[datetime | None] = mapped_column(nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    total_tokens_used: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0"
    )
    total_duration_ms: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0"
    )

    # Celery task ID for status tracking
    celery_task_id: Mapped[str | None] = mapped_column(
        String(255), nullable=True, index=True
    )

    # ── Relationships ────────────────────────────────────────
    pipeline: Mapped["Pipeline"] = relationship(back_populates="runs")
    agent_runs: Mapped[list["AgentRun"]] = relationship(  # noqa: F821
        back_populates="pipeline_run",
        lazy="selectin",
        order_by="AgentRun.created_at.asc()",
    )

    def __repr__(self) -> str:
        return f"<PipelineRun {self.id} [{self.status.value}]>"
