"""
NEXUS Structured Tracing — Context-enriched logging for all pipeline operations.

Every log line includes: run_id, agent_name, pipeline_id, user_id.
Uses structlog for JSON-formatted output in production.
"""

from __future__ import annotations

import structlog


def configure_logging(debug: bool = False) -> None:
    """Configure structlog with JSON rendering for production,
    colored console output for development."""

    shared_processors = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    if debug:
        # Development: colored console output
        structlog.configure(
            processors=[
                *shared_processors,
                structlog.dev.ConsoleRenderer(colors=True),
            ],
            wrapper_class=structlog.make_filtering_bound_logger(10),  # DEBUG
            context_class=dict,
            logger_factory=structlog.PrintLoggerFactory(),
            cache_logger_on_first_use=True,
        )
    else:
        # Production: JSON output
        structlog.configure(
            processors=[
                *shared_processors,
                structlog.processors.JSONRenderer(),
            ],
            wrapper_class=structlog.make_filtering_bound_logger(20),  # INFO
            context_class=dict,
            logger_factory=structlog.PrintLoggerFactory(),
            cache_logger_on_first_use=True,
        )


# Error type classification for agent failures
ERROR_TYPES = {
    "openai": "LLM_ERROR",
    "anthropic": "LLM_ERROR",
    "litellm": "LLM_ERROR",
    "timeout": "TIMEOUT",
    "httpx": "TOOL_ERROR",
    "requests": "TOOL_ERROR",
    "connection": "TOOL_ERROR",
    "quality": "QUALITY_FAIL",
    "validation": "VALIDATION_ERROR",
}


def classify_error(error_message: str) -> str:
    """Classify an error message into a category for observability."""
    lower = error_message.lower()
    for keyword, error_type in ERROR_TYPES.items():
        if keyword in lower:
            return error_type
    return "UNKNOWN"
