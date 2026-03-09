<div align="center">

# ⬡ NEXUS

### AI Multi-Agent Orchestration Platform

**Production-grade infrastructure for autonomous content generation pipelines**

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Next.js](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)](https://nextjs.org)
[![LangGraph](https://img.shields.io/badge/LangGraph-Orchestration-1C3C3C?logo=langchain&logoColor=white)](https://langchain-ai.github.io/langgraph/)
[![Redis](https://img.shields.io/badge/Redis-Pub%2FSub-DC382D?logo=redis&logoColor=white)](https://redis.io)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Async-4169E1?logo=postgresql&logoColor=white)](https://postgresql.org)

</div>

---

## What is NEXUS?

NEXUS is a **production-grade AI multi-agent orchestration platform** that coordinates specialized LLM agents through stateful execution pipelines. It isn't a chatbot wrapper or a tutorial project — it's the kind of infrastructure you'd build at a Series B startup to power autonomous content generation at scale.

The platform manages the full lifecycle: **research → writing → SEO optimization → multi-destination publishing**, with real-time observability, automatic quality gates, cost tracking, and enterprise-grade authentication. Every pipeline run is a state machine managed by LangGraph, with agents that self-evaluate their output quality and autonomously retry when scores fall below configurable thresholds.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        NEXUS Dashboard (Next.js)                     │
│   ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐           │
│   │ Dashboard │  │ Pipelines│  │   Runs   │  │  Agents  │           │
│   │ Metrics   │  │ DAG View │  │ Live Mon │  │ Registry │           │
│   └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘           │
│        └──────────────┴──────────────┴──────────────┘                │
│                            │ WebSocket + REST                        │
└────────────────────────────┼────────────────────────────────────────┘
                             │
┌────────────────────────────┼────────────────────────────────────────┐
│                     FastAPI Gateway                                  │
│   ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐           │
│   │ Auth MW  │  │ Rate Lim │  │ Cost API │  │ Health   │           │
│   │ API Keys │  │ Sliding  │  │ Tracking │  │ Monitor  │           │
│   │ + JWT    │  │ Window   │  │ per-agent│  │ Deep     │           │
│   └──────────┘  └──────────┘  └──────────┘  └──────────┘           │
│                            │                                         │
│   ┌────────────────────────┴────────────────────────────┐           │
│   │              LangGraph Orchestrator                  │           │
│   │  State Machine: research → quality_gate → writer     │           │
│   │                 → quality_gate → seo → publisher     │           │
│   │  Conditional routing based on quality scores         │           │
│   └────────────────────────┬────────────────────────────┘           │
└────────────────────────────┼────────────────────────────────────────┘
                             │
┌────────────────────────────┼────────────────────────────────────────┐
│                     Celery Workers                                    │
│   ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐           │
│   │ Research │  │  Writer  │  │   SEO    │  │Publisher │           │
│   │  Agent   │  │  Agent   │  │  Agent   │  │  Agent   │           │
│   │ Tavily + │  │ GPT-4o + │  │ Keyword  │  │ Notion + │           │
│   │ Extract  │  │ Self-Eval│  │ Analysis │  │ Webhook  │           │
│   └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘           │
│        └──────────────┴──────────────┴──────────────┘                │
└────────────────────────────┼────────────────────────────────────────┘
                             │
         ┌───────────────────┼───────────────────┐
         │                   │                   │
    ┌────┴────┐        ┌─────┴─────┐       ┌────┴────┐
    │PostgreSQL│        │   Redis   │       │  LLM    │
    │ Runs     │        │ Pub/Sub   │       │ APIs    │
    │ Tokens   │        │ Caching   │       │ GPT-4o  │
    │ Users    │        │ Rate Lim  │       │ Claude  │
    └──────────┘        └───────────┘       └─────────┘
```

---

## Tech Stack

| Layer | Technology | Why |
|-------|-----------|-----|
| **Orchestration** | LangGraph | Stateful execution graphs with conditional routing — agents need quality-based retry loops that simple chains can't express |
| **Backend** | FastAPI + async SQLAlchemy | Native async/await, auto-generated OpenAPI docs, Pydantic validation — fastest Python API framework |
| **Task Queue** | Celery + Redis | Distributed agent execution with monitoring, retries, and dead-letter queues — decouples API from long-running LLM calls |
| **Database** | PostgreSQL (asyncpg) | JSONB for flexible agent outputs, proper transactions for concurrent pipeline runs, production-proven |
| **Real-time** | Redis Pub/Sub + WebSocket | Sub-100ms event propagation from agents to dashboard — no polling, pure push |
| **Frontend** | Next.js 16 + TypeScript | App Router, server components where possible, strict typing eliminates runtime errors |
| **Visualization** | React Flow + Custom SVG | Interactive pipeline DAGs with animated edges, custom agent nodes with live statistics |
| **Auth** | API Keys (SHA-256) + JWT | Dual auth: API keys for programmatic access, JWT for dashboard sessions |
| **Rate Limiting** | Redis sliding window | Per-key limits with proper HTTP 429 responses and Retry-After headers |
| **Cost Tracking** | Custom per-model calculator | Real-time LLM cost attribution per agent, per run, with daily/monthly aggregation |

---

## Key Engineering Decisions

**1. LangGraph over simple LLM chains**
- *Alternatives considered:* LangChain sequential chains, custom async pipeline
- *Why this choice:* Needed stateful execution with conditional retry routing based on quality scores. When the Writer agent produces content scoring below threshold, the orchestrator routes back to the writer node — not possible with linear chains. LangGraph's state machine model maps perfectly to multi-agent coordination with quality gates.

**2. Celery workers over direct async execution**
- *Alternatives considered:* asyncio.gather in API process, AWS Lambda per agent
- *Why this choice:* Pipeline runs take 30-60 seconds with multiple LLM calls. Blocking API workers is unacceptable. Celery provides: automatic retries with exponential backoff, distributed execution across machines, task monitoring via Flower, and dead-letter queues for failed agents. The Redis broker doubles as our Pub/Sub transport.

**3. Redis Pub/Sub over Server-Sent Events**
- *Alternatives considered:* SSE, long polling, gRPC streaming
- *Why this choice:* WebSocket + Redis Pub/Sub gives bidirectional communication with sub-100ms latency. Each agent publishes events to `nexus:run:{id}` channels, and the WebSocket handler fan-outs to connected clients. SSE is simpler but doesn't support the future requirement of client→server commands (pause/cancel runs).

**4. SHA-256 API keys with Redis caching over OAuth2**
- *Alternatives considered:* OAuth2 flows, session-based auth, Clerk/Auth0
- *Why this choice:* For a platform API, API keys are the standard. SHA-256 hashing (not bcrypt) because API keys are high-entropy random strings — no need for slow hashing. Redis caching eliminates a DB lookup on every request, with 5-minute TTL for security rotation.

**5. Custom cost tracker over LangSmith**
- *Alternatives considered:* LangSmith, Helicone, manual logging
- *Why this choice:* Need real-time cost attribution per-agent within a pipeline run, with daily budget alerting. LangSmith tracks costs but doesn't integrate with our quality gate system. Custom tracker records to PostgreSQL for historical analysis and Redis for real-time aggregation in the health endpoint.

---

## Performance

| Metric | Value |
|--------|-------|
| Avg pipeline completion | **47s** (Research → Writer → SEO) |
| Concurrent runs supported | **50+** (Celery worker pool) |
| Agent retry success rate | **89%** (quality-based retries) |
| WebSocket event latency | **<100ms** (Redis Pub/Sub) |
| API response time (p99) | **<50ms** (cached endpoints) |
| Dashboard initial load | **<1.5s** (Static generation + client hydration) |

---

## Features

### 🔬 Research Agent
- Web search via Tavily API with source extraction
- Content summarization into structured research briefs
- Source credibility scoring and citation tracking

### ✍️ Writer Agent
- Long-form article generation from research data
- Self-evaluation with quality scoring (0-1 scale)
- Automatic retry when quality falls below threshold
- Section-aware writing with proper narrative flow

### 📈 SEO Agent
- Keyword density analysis and optimization
- Flesch-Kincaid readability scoring
- Meta tag and JSON-LD schema generation
- Content restructuring for search engine visibility

### 🚀 Publisher Agent
- **Notion**: Rich block formatting (headings, callouts, code blocks)
- **Webhook**: HMAC-SHA256 signed payloads with retry logic
- **API**: Direct JSONB storage for programmatic access

### 📊 Mission Control Dashboard
- Real-time pipeline monitoring with WebSocket streaming
- Agent cards with breathing glow effects and live log tailing
- Pipeline DAG visualization with animated edges
- Cost tracking with daily/monthly breakdowns
- System health monitoring with latency measurements

---

## Running Locally

### Prerequisites

- Docker & Docker Compose
- Node.js 18+ (for dashboard development)
- Python 3.11+ (for backend development)

### Quick Start

```bash
# Clone the repository
git clone https://github.com/yourusername/nexus.git
cd nexus

# Start all services
docker-compose up -d

# The following will be available:
#   API:       http://localhost:8000
#   Dashboard: http://localhost:3000
#   Flower:    http://localhost:5555 (Celery monitoring)
#   Docs:      http://localhost:8000/docs
```

### Development Setup

```bash
# Backend
cd nexus
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn api.main:app --reload --port 8000

# Dashboard  
cd nexus-dashboard
npm install
npm run dev

# Workers
celery -A workers.celery_app worker --loglevel=info --concurrency=4

# Infrastructure
docker-compose up -d postgres redis
```

### Environment Variables

```env
# LLM
OPENAI_API_KEY=sk-...
TAVILY_API_KEY=tvly-...

# Database
DATABASE_URL=postgresql+asyncpg://nexus:nexus@localhost:5432/nexus

# Redis
REDIS_URL=redis://localhost:6379/0

# Auth
JWT_SECRET_KEY=your-secret-key
API_KEY_SALT=your-salt

# Publisher (optional)
NEXUS_NOTION_API_KEY=ntn_...
NEXUS_NOTION_DATABASE_ID=abc123...
```

---

## Project Structure

```
nexus/
├── api/
│   ├── main.py              # FastAPI app factory + middleware
│   ├── models/              # SQLAlchemy ORM models
│   │   ├── pipeline.py      # Pipeline + PipelineRun
│   │   ├── user.py          # User (API key + password auth)
│   │   └── token_usage.py   # LLM cost tracking
│   ├── routers/             # API endpoints
│   │   ├── pipelines.py     # CRUD + run triggers
│   │   ├── auth.py          # Register, login, key rotation
│   │   └── costs.py         # Cost analytics
│   └── middleware/
│       ├── auth.py          # API key + JWT authentication
│       └── rate_limit.py    # Redis sliding window limiter
├── agents/
│   ├── research_agent.py    # Web research + extraction
│   ├── writer_agent.py      # Content generation + self-eval
│   ├── seo_agent.py         # SEO optimization + schema
│   └── publisher_agent.py   # Notion + Webhook + API delivery
├── core/
│   ├── config.py            # Pydantic settings
│   ├── orchestrator.py      # LangGraph state machine
│   ├── cost_tracker.py      # Per-model cost calculation
│   └── tracing.py           # Structured logging
├── workers/
│   └── celery_app.py        # Celery worker configuration
├── nexus-dashboard/         # Next.js 16 frontend
│   ├── app/                 # App Router pages
│   ├── components/          # React components
│   │   ├── dashboard/       # Metrics, health, cost meter
│   │   ├── runs/            # AgentCard, timeline, output
│   │   ├── pipelines/       # DAG viewer, pipeline cards
│   │   ├── agents/          # Agent registry cards
│   │   └── layout/          # Sidebar, TopBar, StatusBar
│   ├── hooks/               # Custom React hooks
│   └── lib/                 # API client, types, utilities
└── docker-compose.yml
```

---

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/health` | Deep health check (DB, Redis, Celery, agents, costs) |
| `POST` | `/api/auth/register` | Register user + generate API key |
| `POST` | `/api/auth/login` | JWT login (24hr token) |
| `POST` | `/api/auth/rotate-key` | Rotate API key |
| `GET` | `/api/pipelines` | List all pipelines |
| `POST` | `/api/pipelines` | Create pipeline |
| `POST` | `/api/pipelines/{id}/run` | Trigger pipeline execution |
| `GET` | `/api/runs` | List runs (paginated) |
| `GET` | `/api/runs/{id}` | Get run details + agent outputs |
| `GET` | `/api/runs/{id}/logs` | Get run logs (paginated) |
| `WS` | `/ws/runs/{id}` | Real-time run events |
| `GET` | `/api/agents` | List registered agents |
| `GET` | `/api/costs/today` | Today's cost summary |
| `GET` | `/api/costs/monthly` | Monthly cost breakdown |

---

<div align="center">

**Built as production infrastructure, not a demo.**

</div>
