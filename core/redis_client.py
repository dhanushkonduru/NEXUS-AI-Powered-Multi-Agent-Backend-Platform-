"""
NEXUS Redis Client — Connection pool, Pub/Sub, and agent memory helpers.

Responsibilities:
- Singleton async Redis connection pool
- Pub/Sub event publishing for real-time agent updates
- Agent memory: hash-based KV store scoped by pipeline_run_id
- Output caching by content hash with configurable TTL
"""

from __future__ import annotations

import json
import hashlib
from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import UUID

import redis.asyncio as aioredis

from core.config import get_settings

settings = get_settings()

# ── Connection Pool (module-level singleton) ─────────────────────
_pool: aioredis.Redis | None = None


async def get_redis() -> aioredis.Redis:
    """Return the shared async Redis client. Creates it on first call."""
    global _pool
    if _pool is None:
        _pool = aioredis.from_url(
            settings.redis_url,
            decode_responses=True,
            max_connections=50,
        )
    return _pool


async def close_redis() -> None:
    """Close the Redis connection pool gracefully."""
    global _pool
    if _pool is not None:
        await _pool.aclose()
        _pool = None


# ── Pub/Sub Event Types ─────────────────────────────────────────
class AgentEventType(str, Enum):
    """Lifecycle events emitted by every agent."""

    START = "START"
    PROGRESS = "PROGRESS"
    COMPLETE = "COMPLETE"
    ERROR = "ERROR"
    RETRY = "RETRY"


def _channel_name(run_id: UUID | str) -> str:
    """Pub/Sub channel key scoped to a pipeline run."""
    return f"nexus:run:{run_id}:events"


async def publish_agent_event(
    run_id: UUID | str,
    agent_name: str,
    event_type: AgentEventType,
    data: dict[str, Any] | None = None,
) -> int:
    """Publish a real-time agent event to the run's Pub/Sub channel.

    Returns the number of subscribers that received the message.
    """
    redis = await get_redis()
    payload = json.dumps(
        {
            "agent": agent_name,
            "event": event_type.value,
            "data": data or {},
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    return await redis.publish(_channel_name(run_id), payload)


async def subscribe_to_run(run_id: UUID | str) -> aioredis.client.PubSub:
    """Return a PubSub object subscribed to a run's event channel.

    Usage:
        pubsub = await subscribe_to_run(run_id)
        async for message in pubsub.listen():
            if message["type"] == "message":
                event = json.loads(message["data"])
    """
    redis = await get_redis()
    pubsub = redis.pubsub()
    await pubsub.subscribe(_channel_name(run_id))
    return pubsub


# ── Agent Memory (Redis Hash scoped by run) ─────────────────────
def _memory_key(run_id: UUID | str) -> str:
    return f"nexus:run:{run_id}:memory"


async def set_agent_memory(
    run_id: UUID | str,
    agent_name: str,
    value: dict[str, Any],
    ttl_seconds: int = 3600,
) -> None:
    """Store an agent's output in run-scoped memory (Redis hash field)."""
    redis = await get_redis()
    key = _memory_key(run_id)
    await redis.hset(key, agent_name, json.dumps(value))
    await redis.expire(key, ttl_seconds)


async def get_agent_memory(
    run_id: UUID | str,
    agent_name: str,
) -> dict[str, Any] | None:
    """Retrieve a specific agent's memory from the run scope."""
    redis = await get_redis()
    raw = await redis.hget(_memory_key(run_id), agent_name)
    return json.loads(raw) if raw else None


async def get_all_agent_memory(run_id: UUID | str) -> dict[str, Any]:
    """Retrieve all agent memories for a given pipeline run."""
    redis = await get_redis()
    raw = await redis.hgetall(_memory_key(run_id))
    return {k: json.loads(v) for k, v in raw.items()}


# ── Output Caching by Content Hash ──────────────────────────────
def _cache_key(content_hash: str) -> str:
    return f"nexus:cache:output:{content_hash}"


def hash_content(content: str) -> str:
    """SHA-256 hash for deduplication / cache keying."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


async def get_cached_output(content_hash: str) -> str | None:
    """Check if an agent output is already cached."""
    redis = await get_redis()
    return await redis.get(_cache_key(content_hash))


async def set_cached_output(
    content_hash: str,
    output: str,
    ttl_seconds: int = 7200,
) -> None:
    """Cache an agent output by its content hash."""
    redis = await get_redis()
    await redis.set(_cache_key(content_hash), output, ex=ttl_seconds)
