"""
TokenUsage ORM model — records every LLM call's token consumption and cost.

Each row tracks a single LLM invocation within an agent run: model used,
input/output tokens, and calculated USD cost. Used for billing dashboards,
budget alerts, and per-agent cost attribution.
"""

from __future__ import annotations

import uuid

from sqlalchemy import Float, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from api.models.base import Base


class TokenUsage(Base):
    """Audit record for a single LLM invocation's token usage and cost."""

    __tablename__ = "token_usage"

    pipeline_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pipeline_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    agent_name: Mapped[str] = mapped_column(
        String(100), nullable=False, index=True
    )
    model: Mapped[str] = mapped_column(
        String(100), nullable=False, default="gpt-4o"
    )
    input_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    output_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    cost_usd: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0
    )

    # ── Relationships ────────────────────────────────────────
    pipeline_run: Mapped["PipelineRun"] = relationship(  # noqa: F821
        backref="token_usages",
    )

    def __repr__(self) -> str:
        return (
            f"<TokenUsage {self.agent_name} model={self.model} "
            f"in={self.input_tokens} out={self.output_tokens} ${self.cost_usd:.4f}>"
        )
