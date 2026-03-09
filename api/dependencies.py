"""
FastAPI Dependencies — reusable dependency injection factories.

Provides:
- Database session (async)
- Redis client
- Agent registry (all Phase 1 + Phase 2 agents)
- API key authentication (optional for dev)
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agents.base_agent import BaseAgent
from agents.research_agent import ResearchAgent
from agents.writer_agent import WriterAgent
from agents.seo_agent import SEOAgent
from agents.publisher_agent import PublisherAgent
from api.models.user import User
from core.config import Settings, get_settings
from core.database import get_db_session
from core.redis_client import get_redis

# ── Settings ─────────────────────────────────────────────────────
SettingsDep = Annotated[Settings, Depends(get_settings)]

# ── Database Session ─────────────────────────────────────────────
DbSessionDep = Annotated[AsyncSession, Depends(get_db_session)]

# ── Redis ────────────────────────────────────────────────────────
RedisDep = Annotated[Any, Depends(get_redis)]


# ── Agent Registry ───────────────────────────────────────────────
# Singleton registry of all available agents
_AGENT_REGISTRY: dict[str, BaseAgent] = {}


def _init_registry() -> dict[str, BaseAgent]:
    """Initialize the agent registry with all available agents.

    Phase 2: Now includes Writer, SEO, and Publisher agents.
    """
    global _AGENT_REGISTRY
    if not _AGENT_REGISTRY:
        agents = [
            ResearchAgent(),
            WriterAgent(),
            SEOAgent(),
            PublisherAgent(),
        ]
        _AGENT_REGISTRY = {agent.agent_id: agent for agent in agents}
    return _AGENT_REGISTRY


def get_agent_registry() -> dict[str, BaseAgent]:
    """Return the initialized agent registry."""
    return _init_registry()


AgentRegistryDep = Annotated[dict[str, BaseAgent], Depends(get_agent_registry)]


# ── API Key Authentication ───────────────────────────────────────
async def verify_api_key(
    db: DbSessionDep,
    settings: SettingsDep,
    x_api_key: str | None = Header(None),
) -> User | None:
    """Verify the API key and return the associated user.

    In development mode, authentication is optional.
    In production, a valid API key is required.
    """
    if settings.environment == "development" and not x_api_key:
        return None

    if not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing API key. Provide X-API-Key header.",
        )

    # Hash the provided key and look it up
    from passlib.hash import bcrypt

    result = await db.execute(
        select(User).where(User.is_active == True)  # noqa: E712
    )
    users = result.scalars().all()

    for user in users:
        if bcrypt.verify(x_api_key, user.hashed_api_key):
            return user

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid API key.",
    )


CurrentUserDep = Annotated[User | None, Depends(verify_api_key)]
