"""
NEXUS BaseAgent — Abstract base class for all AI agents.

Every agent in NEXUS inherits from BaseAgent and implements `execute()`.
The base class provides:
- Lifecycle management (start → progress → complete/error)
- Redis Pub/Sub event emission
- PostgreSQL audit logging (AgentRun records)
- Retry logic with exponential backoff
- Timing and token tracking
- Agent memory read/write (scoped by pipeline run)

Design Decision: We use ABC to enforce the contract, but keep the base class
concrete enough that subclasses only need to implement `execute()`. All
cross-cutting concerns (events, persistence, retries) live here.
"""

from __future__ import annotations

import time
import traceback
from abc import ABC, abstractmethod
from typing import Any
from uuid import UUID, uuid4

import structlog
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
    RetryCallState,
)

from api.models.agent_run import AgentRun, AgentStatus
from core.config import get_settings
from core.redis_client import (
    AgentEventType,
    get_agent_memory,
    get_all_agent_memory,
    publish_agent_event,
    set_agent_memory,
)

logger = structlog.get_logger(__name__)
settings = get_settings()


class AgentError(Exception):
    """Raised when an agent execution fails irrecoverably."""

    def __init__(self, message: str, agent_name: str, details: dict | None = None):
        self.agent_name = agent_name
        self.details = details or {}
        super().__init__(message)


class BaseAgent(ABC):
    """Abstract base class for all NEXUS agents.

    Subclasses MUST implement:
        - `execute(input_data, context) -> dict`

    Subclasses MAY override:
        - `get_capability() -> AgentCapability`  (for registry)
        - `validate_input(input_data) -> None`   (pre-run validation)
    """

    # ── Class-level metadata (override in subclasses) ────────
    agent_id: str = "base"
    name: str = "Base Agent"
    description: str = "Abstract base agent"
    version: str = "1.0.0"
    tools: list[str] = []
    supported_models: list[str] = ["gpt-4o"]

    def __init__(self) -> None:
        self._status: AgentStatus = AgentStatus.PENDING
        self._metrics: dict[str, Any] = {
            "tokens_used": 0,
            "duration_ms": 0,
            "retry_count": 0,
        }
        self._logger = logger.bind(agent=self.name)

    # ── Public API ───────────────────────────────────────────

    @property
    def status(self) -> AgentStatus:
        return self._status

    @property
    def metrics(self) -> dict[str, Any]:
        return self._metrics.copy()

    async def run(
        self,
        *,
        input_data: dict[str, Any],
        run_id: UUID,
        pipeline_run_id: UUID,
        db_session: Any,  # AsyncSession — typed as Any to avoid circular imports
    ) -> dict[str, Any]:
        """Execute the agent with full lifecycle management.

        This is the main entry point called by the orchestrator.
        It wraps `execute()` with:
        1. Event emission (START → PROGRESS → COMPLETE/ERROR)
        2. Audit logging to PostgreSQL
        3. Retry logic with exponential backoff
        4. Timing and token tracking

        Returns the agent's output dict.
        """
        agent_run = AgentRun(
            id=uuid4(),
            pipeline_run_id=pipeline_run_id,
            agent_name=self.name,
            status=AgentStatus.PENDING,
            input_data=input_data,
        )
        db_session.add(agent_run)
        await db_session.flush()

        start_time = time.perf_counter()

        try:
            # ── Validate ─────────────────────────────────────
            self.validate_input(input_data)

            # ── Emit START ───────────────────────────────────
            self._status = AgentStatus.RUNNING
            agent_run.status = AgentStatus.RUNNING
            await db_session.flush()

            await self._emit(run_id, AgentEventType.START, {
                "agent_run_id": str(agent_run.id),
                "input_preview": self._truncate(str(input_data), 200),
            })
            self._logger.info("agent_started", run_id=str(run_id))

            # ── Load context from prior agents ───────────────
            context = await get_all_agent_memory(run_id)

            # ── Execute with retries ─────────────────────────
            output = await self._execute_with_retry(
                input_data=input_data,
                context=context,
                run_id=run_id,
            )

            # ── Record duration ──────────────────────────────
            elapsed_ms = int((time.perf_counter() - start_time) * 1000)
            self._metrics["duration_ms"] = elapsed_ms

            # ── Persist output ───────────────────────────────
            agent_run.status = AgentStatus.COMPLETED
            agent_run.output_data = output
            agent_run.tokens_used = self._metrics["tokens_used"]
            agent_run.duration_ms = elapsed_ms
            agent_run.retry_count = self._metrics["retry_count"]
            self._status = AgentStatus.COMPLETED
            await db_session.flush()

            # ── Store in agent memory for downstream agents ──
            await set_agent_memory(run_id, self.name, output)

            # ── Emit COMPLETE ────────────────────────────────
            await self._emit(run_id, AgentEventType.COMPLETE, {
                "agent_run_id": str(agent_run.id),
                "tokens_used": self._metrics["tokens_used"],
                "duration_ms": elapsed_ms,
                "output_preview": self._truncate(str(output), 300),
            })
            self._logger.info(
                "agent_completed",
                run_id=str(run_id),
                duration_ms=elapsed_ms,
                tokens=self._metrics["tokens_used"],
            )

            return output

        except Exception as exc:
            elapsed_ms = int((time.perf_counter() - start_time) * 1000)
            error_msg = f"{type(exc).__name__}: {exc}"

            self._status = AgentStatus.FAILED
            agent_run.status = AgentStatus.FAILED
            agent_run.error_message = error_msg
            agent_run.duration_ms = elapsed_ms
            agent_run.retry_count = self._metrics["retry_count"]
            await db_session.flush()

            await self._emit(run_id, AgentEventType.ERROR, {
                "agent_run_id": str(agent_run.id),
                "error": error_msg,
                "traceback": traceback.format_exc()[-500:],
            })
            self._logger.error(
                "agent_failed",
                run_id=str(run_id),
                error=error_msg,
            )
            raise AgentError(
                message=error_msg,
                agent_name=self.name,
                details={"run_id": str(run_id), "elapsed_ms": elapsed_ms},
            ) from exc

    # ── Abstract Method (subclasses implement this) ──────────

    @abstractmethod
    async def execute(
        self,
        input_data: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """Core agent logic.

        Args:
            input_data: Direct input for this agent step.
            context: Memory from prior agent outputs in this pipeline run.

        Returns:
            A dict with the agent's output (stored in DB and agent memory).
        """
        ...

    # ── Optional Overrides ───────────────────────────────────

    def validate_input(self, input_data: dict[str, Any]) -> None:
        """Pre-execution validation. Override to add custom checks.

        Raises ValueError if input is invalid.
        """
        pass

    def get_capability(self) -> dict[str, Any]:
        """Return agent capability info for the registry endpoint."""
        return {
            "name": self.agent_id,
            "display_name": self.name,
            "description": self.description,
            "version": self.version,
            "tools": self.tools,
            "supported_models": self.supported_models,
            "input_schema": {},
            "output_schema": {},
        }

    # ── Internal Helpers ─────────────────────────────────────

    async def _execute_with_retry(
        self,
        input_data: dict[str, Any],
        context: dict[str, Any],
        run_id: UUID,
    ) -> dict[str, Any]:
        """Wrap execute() with tenacity retry + exponential backoff."""

        @retry(
            stop=stop_after_attempt(settings.agent_max_retries),
            wait=wait_exponential(
                multiplier=settings.agent_retry_base_delay,
                min=1,
                max=30,
            ),
            retry=retry_if_exception_type(Exception),
            before_sleep=self._on_retry(run_id),
            reraise=True,
        )
        async def _inner() -> dict[str, Any]:
            return await self.execute(input_data, context)

        return await _inner()

    def _on_retry(self, run_id: UUID):
        """Callback fired before each retry sleep."""

        async def _callback(retry_state: RetryCallState) -> None:
            self._metrics["retry_count"] = retry_state.attempt_number
            self._status = AgentStatus.RETRYING
            await self._emit(run_id, AgentEventType.RETRY, {
                "attempt": retry_state.attempt_number,
                "max_attempts": settings.agent_max_retries,
                "wait_seconds": getattr(retry_state.next_action, "sleep", 0),
            })
            self._logger.warning(
                "agent_retrying",
                attempt=retry_state.attempt_number,
                run_id=str(run_id),
            )

        return _callback

    async def emit_progress(
        self,
        run_id: UUID,
        message: str,
        data: dict[str, Any] | None = None,
    ) -> None:
        """Emit a PROGRESS event (call from within execute())."""
        payload = {"message": message, **(data or {})}
        await self._emit(run_id, AgentEventType.PROGRESS, payload)

    async def _emit(
        self,
        run_id: UUID,
        event_type: AgentEventType,
        data: dict[str, Any],
    ) -> None:
        """Publish event to Redis Pub/Sub."""
        await publish_agent_event(
            run_id=run_id,
            agent_name=self.name,
            event_type=event_type,
            data=data,
        )

    @staticmethod
    def _truncate(text: str, max_len: int = 200) -> str:
        """Truncate text for event previews."""
        return text[:max_len] + "…" if len(text) > max_len else text
