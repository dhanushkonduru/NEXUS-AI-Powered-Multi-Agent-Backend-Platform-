"""
NEXUS Cost Tracker — Token usage recording and cost calculation.

Tracks per-LLM-call costs, aggregates daily/monthly spend via Redis,
and provides cost breakdowns per agent and per run.

TOKEN COSTS (update when models change):
  GPT-4o:        input $2.50/1M,  output $10.00/1M
  GPT-4o-mini:   input $0.15/1M,  output $0.60/1M
  Claude Sonnet: input $3.00/1M,  output $15.00/1M
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any
from uuid import UUID, uuid4

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from api.models.token_usage import TokenUsage
from core.redis_client import get_redis

logger = structlog.get_logger(__name__)

# ── Pricing Matrix ──────────────────────────────────────────────
# (input_per_million, output_per_million) in USD
MODEL_PRICING: dict[str, tuple[float, float]] = {
    "gpt-4o": (2.50, 10.00),
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4-turbo": (10.00, 30.00),
    "gpt-3.5-turbo": (0.50, 1.50),
    "claude-3-5-sonnet": (3.00, 15.00),
    "claude-3-opus": (15.00, 75.00),
    "claude-3-haiku": (0.25, 1.25),
}

DEFAULT_PRICING = (2.50, 10.00)  # Assume GPT-4o if unknown


class CostTracker:
    """Centralized cost tracking for all LLM usage in NEXUS."""

    @staticmethod
    def calculate_cost(
        model: str,
        input_tokens: int,
        output_tokens: int,
    ) -> float:
        """Calculate USD cost for a single LLM call.

        Returns cost in USD (float, e.g. 0.0125).
        """
        pricing = MODEL_PRICING.get(model, DEFAULT_PRICING)
        input_cost = (input_tokens / 1_000_000) * pricing[0]
        output_cost = (output_tokens / 1_000_000) * pricing[1]
        return round(input_cost + output_cost, 6)

    @staticmethod
    async def record_usage(
        *,
        db_session: AsyncSession,
        run_id: UUID,
        agent_name: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
    ) -> float:
        """Record token usage to DB and update Redis daily aggregate.

        Returns the cost in USD for this usage record.
        """
        cost = CostTracker.calculate_cost(model, input_tokens, output_tokens)

        # ── Persist to PostgreSQL ─────────────────────────────
        usage = TokenUsage(
            id=uuid4(),
            pipeline_run_id=run_id,
            agent_name=agent_name,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost,
        )
        db_session.add(usage)
        await db_session.flush()

        # ── Update Redis daily aggregate ──────────────────────
        try:
            redis = await get_redis()
            today = date.today().isoformat()
            key = f"nexus:costs:daily:{today}"
            await redis.incrbyfloat(key, cost)
            await redis.expire(key, 86400 * 90)  # Keep 90 days
        except Exception as exc:
            logger.warning("cost_tracker_redis_update_failed", error=str(exc))

        logger.info(
            "token_usage_recorded",
            run_id=str(run_id),
            agent=agent_name,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost,
        )

        return cost

    @staticmethod
    async def get_run_cost(
        db_session: AsyncSession,
        run_id: UUID,
    ) -> dict[str, Any]:
        """Get total cost and per-agent breakdown for a specific run."""
        result = await db_session.execute(
            select(TokenUsage).where(TokenUsage.pipeline_run_id == run_id)
        )
        usages = result.scalars().all()

        by_agent: dict[str, float] = {}
        total = 0.0
        for u in usages:
            total += u.cost_usd
            by_agent[u.agent_name] = by_agent.get(u.agent_name, 0.0) + u.cost_usd

        return {
            "run_id": str(run_id),
            "total_usd": round(total, 6),
            "by_agent": {k: round(v, 6) for k, v in by_agent.items()},
        }

    @staticmethod
    async def get_daily_cost(target_date: date | None = None) -> float:
        """Get total cost for a specific day from Redis cache."""
        try:
            redis = await get_redis()
            day_str = (target_date or date.today()).isoformat()
            val = await redis.get(f"nexus:costs:daily:{day_str}")
            return float(val) if val else 0.0
        except Exception:
            return 0.0

    @staticmethod
    async def get_monthly_cost(
        db_session: AsyncSession,
        year: int,
        month: int,
    ) -> dict[str, Any]:
        """Get total cost for a month with daily breakdown from DB."""
        start = datetime(year, month, 1, tzinfo=timezone.utc)
        if month == 12:
            end = datetime(year + 1, 1, 1, tzinfo=timezone.utc)
        else:
            end = datetime(year, month + 1, 1, tzinfo=timezone.utc)

        # Total
        total_result = await db_session.execute(
            select(func.coalesce(func.sum(TokenUsage.cost_usd), 0.0)).where(
                TokenUsage.created_at >= start,
                TokenUsage.created_at < end,
            )
        )
        total = float(total_result.scalar_one())

        # Daily breakdown
        daily_result = await db_session.execute(
            select(
                func.date_trunc("day", TokenUsage.created_at).label("day"),
                func.sum(TokenUsage.cost_usd).label("cost"),
            )
            .where(
                TokenUsage.created_at >= start,
                TokenUsage.created_at < end,
            )
            .group_by("day")
            .order_by("day")
        )

        by_day = [
            {"date": row.day.isoformat(), "usd": round(float(row.cost), 6)}
            for row in daily_result.all()
        ]

        return {
            "year": year,
            "month": month,
            "total_usd": round(total, 6),
            "by_day": by_day,
        }

    @staticmethod
    async def get_today_summary(
        db_session: AsyncSession,
    ) -> dict[str, Any]:
        """Get today's cost summary with run count and per-agent breakdown."""
        today_start = datetime.now(timezone.utc).replace(
            hour=0, minute=0, second=0, microsecond=0
        )

        # Total cost + run count
        result = await db_session.execute(
            select(
                func.coalesce(func.sum(TokenUsage.cost_usd), 0.0).label("total"),
                func.count(func.distinct(TokenUsage.pipeline_run_id)).label("runs"),
            ).where(TokenUsage.created_at >= today_start)
        )
        row = result.one()

        # By agent
        agent_result = await db_session.execute(
            select(
                TokenUsage.agent_name,
                func.sum(TokenUsage.cost_usd).label("cost"),
                func.sum(TokenUsage.input_tokens).label("input_tokens"),
                func.sum(TokenUsage.output_tokens).label("output_tokens"),
            )
            .where(TokenUsage.created_at >= today_start)
            .group_by(TokenUsage.agent_name)
        )

        by_agent = {
            r.agent_name: {
                "cost_usd": round(float(r.cost), 6),
                "input_tokens": int(r.input_tokens),
                "output_tokens": int(r.output_tokens),
            }
            for r in agent_result.all()
        }

        return {
            "total_usd": round(float(row.total), 6),
            "runs_count": int(row.runs),
            "by_agent": by_agent,
        }
