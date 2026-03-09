# ================================================================
# NEXUS — Multi-stage Dockerfile
# ================================================================
# Stages: base → api | worker
# ================================================================

# ── Base Stage ────────────────────────────────────────────────
FROM python:3.12-slim AS base

WORKDIR /app

# System deps
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        build-essential \
        libpq-dev \
        curl \
    && rm -rf /var/lib/apt/lists/*

# Python deps
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy source
COPY . .

# ── API Stage ─────────────────────────────────────────────────
FROM base AS api

EXPOSE 8000

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]

# ── Worker Stage ──────────────────────────────────────────────
FROM base AS worker

CMD ["celery", "-A", "workers.celery_app:celery_app", "worker", \
     "--loglevel=info", "--concurrency=4", "--queues=pipeline,agents"]
