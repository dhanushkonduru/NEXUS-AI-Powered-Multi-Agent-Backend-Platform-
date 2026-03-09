"""
Common Pydantic schemas shared across endpoints.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    """System health check response."""

    status: str = "ok"
    version: str
    postgres: bool
    redis: bool
    celery_workers: int
    timestamp: datetime


class ErrorResponse(BaseModel):
    """Standard error envelope."""

    detail: str
    error_code: str | None = None


class PaginationParams(BaseModel):
    """Shared pagination parameters."""

    page: int = 1
    page_size: int = 20


class PaginatedResponse(BaseModel):
    """Generic paginated wrapper."""

    model_config = ConfigDict(from_attributes=True)

    total: int
    page: int
    page_size: int
    pages: int


class TimestampMixin(BaseModel):
    """Mixin for created_at / updated_at fields."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    updated_at: datetime
