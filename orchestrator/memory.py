"""
NEXUS Agent Memory — Redis-backed shared memory for inter-agent communication.

Provides:
- Per-agent context storage scoped by pipeline_run_id
- Cross-agent context retrieval for downstream agents
- Automatic TTL (24 hours) on all memory keys
- Cleanup on pipeline completion
- Event buffer for late-connecting WebSocket clients

Design Decision: We use Redis HSET with a composite key
(nexus:memory:{run_id}:{agent_name}) so each agent's memory is
independently addressable, while HGETALL on the run scope gives
the orchestrator a full picture of all agent outputs.
"""

from __future__ import annotations

import json
from typing import Any
from uuid import UUID

import structlog

from core.redis_client import get_redis

logger = structlog.get_logger(__name__)

# Default TTL for memory keys: 24 hours
MEMORY_TTL_SECONDS = 86400

# Event buffer settings
EVENT_BUFFER_MAX_SIZE = 100
EVENT_BUFFER_TTL_SECONDS = 3600  # 1 hour


def _memory_key(run_id: UUID | str, agent_name: str) -> str:
    """Redis hash key scoped to a specific agent's memory within a run."""
    return f"nexus:memory:{run_id}:{agent_name}"


def _run_memory_pattern(run_id: UUID | str) -> str:
    """Pattern for scanning all memory keys for a given run."""
    return f"nexus:memory:{run_id}:*"


def _event_buffer_key(run_id: UUID | str) -> str:
    """Redis list key for buffering recent events (for late-connecting clients)."""
    return f"nexus:run:{run_id}:event_buffer"


class RedisAgentMemory:
    """Redis-backed agent memory for inter-agent communication.

    Each agent writes its output to a dedicated hash keyed by
    (run_id, agent_name). The orchestrator and downstream agents
    can read any upstream agent's output by name, or bulk-fetch
    all agent outputs for a given run.

    All keys expire after 24 hours to prevent unbounded growth.
    """

    @staticmethod
    async def save_context(
        run_id: UUID | str,
        agent_name: str,
        key: str,
        value: Any,
        ttl_seconds: int = MEMORY_TTL_SECONDS,
    ) -> None:
        """Store a key-value pair in an agent's run-scoped memory.

        Args:
            run_id: Pipeline run identifier.
            agent_name: Name of the agent that owns this context.
            key: Context key (e.g., "output", "metadata").
            value: Context value (will be JSON-serialized).
            ttl_seconds: Time-to-live in seconds (default: 24h).
        """
        redis = await get_redis()
        mem_key = _memory_key(run_id, agent_name)
        serialized = json.dumps(value, default=str)
        await redis.hset(mem_key, key, serialized)
        await redis.expire(mem_key, ttl_seconds)
        logger.debug(
            "memory_saved",
            run_id=str(run_id),
            agent=agent_name,
            key=key,
        )

    @staticmethod
    async def get_context(
        run_id: UUID | str,
        agent_name: str,
        key: str,
    ) -> Any | None:
        """Retrieve a specific context value from an agent's memory.

        Args:
            run_id: Pipeline run identifier.
            agent_name: Name of the agent that owns this context.
            key: Context key to retrieve.

        Returns:
            Deserialized value, or None if not found.
        """
        redis = await get_redis()
        raw = await redis.hget(_memory_key(run_id, agent_name), key)
        if raw is None:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return raw

    @staticmethod
    async def get_agent_full_context(
        run_id: UUID | str,
        agent_name: str,
    ) -> dict[str, Any]:
        """Retrieve all context for a specific agent.

        Returns:
            Dict mapping context keys to their deserialized values.
        """
        redis = await get_redis()
        raw = await redis.hgetall(_memory_key(run_id, agent_name))
        result: dict[str, Any] = {}
        for k, v in raw.items():
            try:
                result[k] = json.loads(v)
            except json.JSONDecodeError:
                result[k] = v
        return result

    @staticmethod
    async def get_all_context(
        run_id: UUID | str,
    ) -> dict[str, dict[str, Any]]:
        """Retrieve all agents' memory for a given pipeline run.

        Scans all memory keys matching the run_id pattern and
        returns a nested dict: { agent_name: { key: value, ... }, ... }

        Returns:
            Dict mapping agent names to their full context dicts.
        """
        redis = await get_redis()
        pattern = _run_memory_pattern(run_id)
        all_context: dict[str, dict[str, Any]] = {}

        # Use SCAN to avoid blocking on large keyspaces
        async for key in redis.scan_iter(match=pattern, count=100):
            # Extract agent_name from key: nexus:memory:{run_id}:{agent_name}
            parts = key.split(":")
            if len(parts) >= 4:
                agent_name = parts[-1]
                raw = await redis.hgetall(key)
                agent_ctx: dict[str, Any] = {}
                for k, v in raw.items():
                    try:
                        agent_ctx[k] = json.loads(v)
                    except json.JSONDecodeError:
                        agent_ctx[k] = v
                all_context[agent_name] = agent_ctx

        return all_context

    @staticmethod
    async def clear_context(run_id: UUID | str) -> int:
        """Delete all memory keys for a pipeline run.

        Called on pipeline completion or cleanup.

        Returns:
            Number of keys deleted.
        """
        redis = await get_redis()
        pattern = _run_memory_pattern(run_id)
        keys_deleted = 0

        async for key in redis.scan_iter(match=pattern, count=100):
            await redis.delete(key)
            keys_deleted += 1

        # Also clean up the event buffer
        buffer_key = _event_buffer_key(run_id)
        if await redis.exists(buffer_key):
            await redis.delete(buffer_key)
            keys_deleted += 1

        logger.info(
            "memory_cleared",
            run_id=str(run_id),
            keys_deleted=keys_deleted,
        )
        return keys_deleted

    # ── Event Buffer (for late-connecting WebSocket clients) ──────

    @staticmethod
    async def buffer_event(
        run_id: UUID | str,
        event_data: dict[str, Any],
    ) -> None:
        """Buffer a pipeline event for late-connecting clients.

        Maintains a capped list of the last N events so that
        clients connecting mid-run can catch up.

        Args:
            run_id: Pipeline run identifier.
            event_data: Event payload to buffer.
        """
        redis = await get_redis()
        key = _event_buffer_key(run_id)
        serialized = json.dumps(event_data, default=str)

        # Push to the right, trim from the left (keep last N)
        await redis.rpush(key, serialized)
        await redis.ltrim(key, -EVENT_BUFFER_MAX_SIZE, -1)
        await redis.expire(key, EVENT_BUFFER_TTL_SECONDS)

    @staticmethod
    async def get_buffered_events(
        run_id: UUID | str,
    ) -> list[dict[str, Any]]:
        """Retrieve all buffered events for a run.

        Used by WebSocket clients connecting mid-run to catch up
        on events they missed.

        Returns:
            List of event dicts in chronological order.
        """
        redis = await get_redis()
        key = _event_buffer_key(run_id)
        raw_events = await redis.lrange(key, 0, -1)

        events: list[dict[str, Any]] = []
        for raw in raw_events:
            try:
                events.append(json.loads(raw))
            except json.JSONDecodeError:
                continue
        return events


# ── Convenience Re-exports ──────────────────────────────────────

async def get_context_for_agent(
    run_id: UUID | str,
    agent_name: str,
    depends_on: list[str] | None = None,
) -> dict[str, Any]:
    """Build a context dict containing outputs from upstream agents.

    If depends_on is provided, only fetch those specific agents'
    contexts. Otherwise, fetch all available agent contexts.

    Args:
        run_id: Pipeline run ID.
        agent_name: Current agent name (for logging).
        depends_on: Optional list of upstream agent names.

    Returns:
        Dict mapping upstream agent names to their output dicts.
    """
    memory = RedisAgentMemory()

    if not depends_on:
        # No specific dependencies — return all available memory
        all_ctx = await memory.get_all_context(run_id)
        # Flatten: return the "output" key from each agent's context
        result: dict[str, Any] = {}
        for name, ctx in all_ctx.items():
            result[name] = ctx.get("output", ctx)
        return result

    result = {}
    for dep_name in depends_on:
        ctx = await memory.get_agent_full_context(run_id, dep_name)
        if ctx:
            result[dep_name] = ctx.get("output", ctx)

    return result


__all__ = [
    "RedisAgentMemory",
    "get_context_for_agent",
    "MEMORY_TTL_SECONDS",
    "EVENT_BUFFER_MAX_SIZE",
]
