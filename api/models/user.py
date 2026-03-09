"""
User ORM model — API key + password authentication and ownership tracking.

Supports two auth flows:
1. API Key: SHA-256 hashed, cached in Redis for 5min
2. JWT: bcrypt-hashed password, 24hr access tokens
"""

from __future__ import annotations

from sqlalchemy import String, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from api.models.base import Base


class User(Base):
    """Platform user with hashed API key and password for authentication."""

    __tablename__ = "users"

    email: Mapped[str] = mapped_column(
        String(255), unique=True, index=True, nullable=False
    )
    hashed_password: Mapped[str | None] = mapped_column(
        String(512), nullable=True,
        comment="bcrypt hash of user password (for JWT auth flow)",
    )
    hashed_api_key: Mapped[str] = mapped_column(
        String(512), nullable=False,
        comment="SHA-256 hash of the API key (for X-API-Key auth flow)",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true"
    )
    display_name: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )

    # ── Relationships ────────────────────────────────────────
    pipelines: Mapped[list["Pipeline"]] = relationship(  # noqa: F821
        back_populates="created_by_user",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<User {self.email}>"
