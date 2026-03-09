"""
Celery Application — Task queue configuration.

Uses Redis as both broker and result backend.
Configured for:
- JSON serialization (safe for cross-language compatibility)
- Late acknowledgement (tasks only ACK after completion — prevents loss)
- Task result expiration (7 days)
- Autodiscovery of tasks from workers.tasks module
"""

from __future__ import annotations

from celery import Celery

from core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "nexus",
    broker=settings.celery_broker,
    backend=settings.celery_backend,
)

# ── Configuration ────────────────────────────────────────────────
celery_app.conf.update(
    # Serialization
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",

    # Timezone
    timezone="UTC",
    enable_utc=True,

    # Result backend
    result_expires=60 * 60 * 24 * 7,  # 7 days

    # Reliability
    task_acks_late=True,                # ACK after task completes
    worker_prefetch_multiplier=1,       # One task at a time per worker
    task_reject_on_worker_lost=True,    # Re-queue if worker dies

    # Retry
    task_default_retry_delay=5,
    task_max_retries=3,

    # Monitoring
    worker_send_task_events=True,
    task_send_sent_event=True,

    # Task routing
    task_routes={
        "workers.tasks.execute_pipeline_run": {"queue": "pipeline"},
        "workers.tasks.execute_single_agent": {"queue": "agents"},
    },
)

# Autodiscover tasks
celery_app.autodiscover_tasks(["workers"])
