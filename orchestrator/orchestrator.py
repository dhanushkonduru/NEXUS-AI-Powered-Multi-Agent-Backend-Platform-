"""
NEXUS Orchestrator — LangGraph StateGraph pipeline executor.

This is the core of NEXUS Phase 2. It builds a LangGraph StateGraph
where each node is an agent execution, and edges are conditional
based on quality scores (retry if quality < threshold).

Architecture:
  StateGraph(PipelineState)
    ├── "research" node  → ResearchAgent.run()
    ├── "evaluate_research" → quality gate (retry or proceed)
    ├── "writer" node    → WriterAgent.run()
    ├── "evaluate_writer" → quality gate (retry or proceed)
    ├── "seo" node       → SEOAgent.run()
    ├── "evaluate_seo"   → quality gate (retry or proceed)
    └── END

Design Decisions:
- Why LangGraph over simple chains? Stateful, supports cyclical graphs
  for retry loops, conditional routing based on quality, and checkpoints.
- Each node wraps a BaseAgent with full lifecycle (events, DB logging).
- The graph is compiled once and reused across pipeline runs.
- PipelineState is a TypedDict carrying all data through the graph.
"""

from __future__ import annotations

import time
import traceback
from datetime import datetime, timezone
from typing import Any, Literal
from uuid import UUID, uuid4

import structlog
from langgraph.graph import END, StateGraph

from agents.base_agent import AgentError, BaseAgent
from agents.research_agent import ResearchAgent
from agents.writer_agent import WriterAgent
from agents.seo_agent import SEOAgent
from agents.publisher_agent import PublisherAgent
from core.redis_client import AgentEventType, publish_agent_event
from orchestrator.memory import RedisAgentMemory

logger = structlog.get_logger(__name__)


# ── Pipeline State ──────────────────────────────────────────────


class PipelineState(dict):
    """State object carried through the LangGraph pipeline.

    Using dict subclass for LangGraph compatibility while maintaining
    type safety through accessor methods.

    Keys:
        task_id: Unique task identifier
        run_id: Pipeline run UUID (string)
        user_id: User who triggered the run
        topic: The research/writing topic
        pipeline_config: Full pipeline configuration dict
        input_data: Original user input
        agent_outputs: Dict of agent_name → output
        current_agent: Name of the currently executing agent
        status: Pipeline status (running/completed/failed)
        errors: List of error messages
        quality_scores: Dict of agent_name → quality score
        retry_counts: Dict of agent_name → retry count
        total_tokens: Running total of tokens used
        max_retries: Max retries per agent
        quality_threshold: Minimum quality score to proceed
        db_session: Database session (passed through, not serialized)
    """
    pass


# ── Node Functions ──────────────────────────────────────────────

# Agent singletons (re-used across runs)
_research_agent = ResearchAgent()
_writer_agent = WriterAgent()
_seo_agent = SEOAgent()
_publisher_agent = PublisherAgent()

_AGENTS: dict[str, BaseAgent] = {
    "research": _research_agent,
    "writer": _writer_agent,
    "seo": _seo_agent,
    "publisher": _publisher_agent,
}


async def _execute_agent_node(
    state: PipelineState,
    agent: BaseAgent,
    agent_name: str,
) -> PipelineState:
    """Execute a single agent within the pipeline graph.

    This is the core node function. It:
    1. Emits START event
    2. Runs the agent with proper input/context
    3. Stores output in state and Redis memory
    4. Records quality scores
    5. Emits COMPLETE/ERROR event

    Args:
        state: Current pipeline state.
        agent: The BaseAgent instance to execute.
        agent_name: Agent name for state tracking.

    Returns:
        Updated pipeline state.
    """
    run_id = state.get("run_id", "")
    topic = state.get("topic", "")
    db_session = state.get("db_session")

    state["current_agent"] = agent_name

    # Emit START event
    await publish_agent_event(
        run_id=run_id,
        agent_name=agent_name,
        event_type=AgentEventType.START,
        data={"topic": topic},
    )

    # Buffer the event for late-connecting clients
    await RedisAgentMemory.buffer_event(run_id, {
        "agent": agent_name,
        "event": "START",
        "data": {"topic": topic},
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    try:
        # Build agent input
        agent_input = {
            "topic": topic,
            "_run_id": run_id,
            **state.get("input_data", {}),
        }

        # Execute the agent
        pipeline_run_id = UUID(run_id) if run_id else uuid4()
        output = await agent.run(
            input_data=agent_input,
            run_id=pipeline_run_id,
            pipeline_run_id=pipeline_run_id,
            db_session=db_session,
        )

        # Store output in state
        agent_outputs = state.get("agent_outputs", {})
        agent_outputs[agent_name] = output
        state["agent_outputs"] = agent_outputs

        # Store quality score
        quality = output.get("quality_score", 0.7)
        quality_scores = state.get("quality_scores", {})
        quality_scores[agent_name] = quality
        state["quality_scores"] = quality_scores

        # Track tokens
        tokens = agent.metrics.get("tokens_used", 0)
        state["total_tokens"] = state.get("total_tokens", 0) + tokens

        # Save to Redis memory for downstream agents
        await RedisAgentMemory.save_context(
            run_id=run_id,
            agent_name=agent.name,
            key="output",
            value=output,
        )

        # Emit COMPLETE event
        event_data = {
            "quality_score": quality,
            "tokens_used": tokens,
            "output_preview": str(output)[:200],
        }
        await publish_agent_event(
            run_id=run_id,
            agent_name=agent_name,
            event_type=AgentEventType.COMPLETE,
            data=event_data,
        )
        await RedisAgentMemory.buffer_event(run_id, {
            "agent": agent_name,
            "event": "COMPLETE",
            "data": event_data,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

        logger.info(
            "agent_node_completed",
            agent=agent_name,
            quality=quality,
            tokens=tokens,
        )

    except Exception as exc:
        errors = state.get("errors", [])
        errors.append(f"{agent_name}: {str(exc)}")
        state["errors"] = errors

        # Emit ERROR event
        error_data = {
            "error": str(exc),
            "traceback": traceback.format_exc()[-300:],
        }
        await publish_agent_event(
            run_id=run_id,
            agent_name=agent_name,
            event_type=AgentEventType.ERROR,
            data=error_data,
        )
        await RedisAgentMemory.buffer_event(run_id, {
            "agent": agent_name,
            "event": "ERROR",
            "data": error_data,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

        logger.error("agent_node_failed", agent=agent_name, error=str(exc))

    return state


# ── Individual Node Functions (for LangGraph) ────────────────────


async def research_node(state: PipelineState) -> PipelineState:
    """Execute the Research Agent."""
    return await _execute_agent_node(state, _research_agent, "research")


async def writer_node(state: PipelineState) -> PipelineState:
    """Execute the Writer Agent."""
    return await _execute_agent_node(state, _writer_agent, "writer")


async def seo_node(state: PipelineState) -> PipelineState:
    """Execute the SEO Agent."""
    return await _execute_agent_node(state, _seo_agent, "seo")


async def publisher_node(state: PipelineState) -> PipelineState:
    """Execute the Publisher Agent."""
    return await _execute_agent_node(state, _publisher_agent, "publisher")


# ── Quality Gate Functions ──────────────────────────────────────


def _make_quality_gate(agent_name: str, next_node: str):
    """Factory for quality gate conditional edge functions.

    Returns a function that checks the agent's quality score against
    the threshold and either proceeds to the next node or retries.

    Quality Gate Logic:
    - If quality_score >= threshold → proceed to next_node
    - If quality_score < threshold AND retries < max_retries → retry
    - If quality_score < threshold AND retries >= max_retries → proceed anyway
    - If agent errored → proceed (don't retry errors in quality gate)
    """

    def quality_gate(state: PipelineState) -> str:
        threshold = state.get("quality_threshold", 0.6)
        max_retries = state.get("max_retries", 2)
        quality_scores = state.get("quality_scores", {})
        retry_counts = state.get("retry_counts", {})

        score = quality_scores.get(agent_name, 0.7)
        retries = retry_counts.get(agent_name, 0)

        if score >= threshold:
            logger.info(
                "quality_gate_passed",
                agent=agent_name,
                score=score,
                threshold=threshold,
                next=next_node,
            )
            return next_node
        elif retries < max_retries:
            # Increment retry count
            retry_counts[agent_name] = retries + 1
            state["retry_counts"] = retry_counts
            logger.warning(
                "quality_gate_retry",
                agent=agent_name,
                score=score,
                threshold=threshold,
                retry=retries + 1,
                max_retries=max_retries,
            )
            return agent_name  # Retry the same agent
        else:
            logger.warning(
                "quality_gate_max_retries",
                agent=agent_name,
                score=score,
                threshold=threshold,
                retries=retries,
                message="Proceeding despite low quality — max retries reached",
            )
            return next_node

    return quality_gate


# ── Graph Builder ───────────────────────────────────────────────


def build_content_pipeline_graph(
    include_publisher: bool = False,
) -> StateGraph:
    """Build the LangGraph StateGraph for the content pipeline.

    Graph structure:
        research → evaluate_research → writer → evaluate_writer → seo → evaluate_seo → END
                   ↑ (retry)                     ↑ (retry)                ↑ (retry)

    If include_publisher is True, adds a publisher node after seo.

    Returns:
        Compiled StateGraph ready for invocation.
    """
    graph = StateGraph(PipelineState)

    # ── Add nodes ───────────────────────────────────────────
    graph.add_node("research", research_node)
    graph.add_node("writer", writer_node)
    graph.add_node("seo", seo_node)

    if include_publisher:
        graph.add_node("publisher", publisher_node)

    # ── Set entry point ─────────────────────────────────────
    graph.set_entry_point("research")

    # ── Add conditional edges (quality gates) ────────────────
    # After research: if quality >= threshold → writer, else retry research
    graph.add_conditional_edges(
        "research",
        _make_quality_gate("research", "writer"),
        {
            "writer": "writer",
            "research": "research",  # retry
        },
    )

    # After writer: if quality >= threshold → seo, else retry writer
    graph.add_conditional_edges(
        "writer",
        _make_quality_gate("writer", "seo"),
        {
            "seo": "seo",
            "writer": "writer",  # retry
        },
    )

    if include_publisher:
        # After seo: if quality >= threshold → publisher, else retry seo
        graph.add_conditional_edges(
            "seo",
            _make_quality_gate("seo", "publisher"),
            {
                "publisher": "publisher",
                "seo": "seo",  # retry
            },
        )
        # Publisher → END
        graph.add_edge("publisher", END)
    else:
        # After seo: if quality >= threshold → END, else retry seo
        graph.add_conditional_edges(
            "seo",
            _make_quality_gate("seo", "__end__"),
            {
                "__end__": END,
                "seo": "seo",  # retry
            },
        )

    return graph


def build_pipeline_graph_from_config(
    config: dict[str, Any],
) -> StateGraph:
    """Build a StateGraph from a pipeline configuration dict.

    This is the dynamic version that reads agent names from config
    and builds the graph accordingly.

    Args:
        config: Pipeline configuration with 'nodes' list.

    Returns:
        Compiled StateGraph.
    """
    nodes = config.get("nodes", [])
    if not nodes:
        raise ValueError("Pipeline config must have at least one node")

    graph = StateGraph(PipelineState)

    # Map agent names to node functions
    node_funcs = {
        "research": research_node,
        "writer": writer_node,
        "seo": seo_node,
        "publisher": publisher_node,
    }

    agent_names = [n.get("agent_name", n) if isinstance(n, dict) else n for n in nodes]

    # Add all nodes
    for name in agent_names:
        if name in node_funcs:
            graph.add_node(name, node_funcs[name])
        else:
            logger.warning(f"Unknown agent '{name}' in pipeline config, skipping")

    # Set entry point to first agent
    graph.set_entry_point(agent_names[0])

    # Add conditional edges between sequential nodes
    for i in range(len(agent_names) - 1):
        current = agent_names[i]
        next_agent = agent_names[i + 1]

        graph.add_conditional_edges(
            current,
            _make_quality_gate(current, next_agent),
            {
                next_agent: next_agent,
                current: current,  # retry
            },
        )

    # Last agent → END
    last_agent = agent_names[-1]
    graph.add_conditional_edges(
        last_agent,
        _make_quality_gate(last_agent, "__end__"),
        {
            "__end__": END,
            last_agent: last_agent,  # retry
        },
    )

    return graph


# ── Pipeline Runner ─────────────────────────────────────────────


async def run_pipeline(
    run_id: str,
    topic: str,
    pipeline_config: dict[str, Any],
    db_session: Any,
    user_id: str = "system",
) -> PipelineState:
    """Run a full pipeline using the LangGraph orchestrator.

    This is the main entry point called by the Celery task.

    Args:
        run_id: Pipeline run UUID (string).
        topic: The research/writing topic.
        pipeline_config: Pipeline configuration dict.
        db_session: Async SQLAlchemy session.
        user_id: User who triggered the run.

    Returns:
        Final PipelineState with all agent outputs.
    """
    logger.info(
        "pipeline_starting",
        run_id=run_id,
        topic=topic,
    )

    # Build initial state
    initial_state = PipelineState({
        "task_id": str(uuid4()),
        "run_id": run_id,
        "user_id": user_id,
        "topic": topic,
        "pipeline_config": pipeline_config,
        "input_data": {"topic": topic},
        "agent_outputs": {},
        "current_agent": "",
        "status": "running",
        "errors": [],
        "quality_scores": {},
        "retry_counts": {},
        "total_tokens": 0,
        "max_retries": pipeline_config.get("max_retries", 2),
        "quality_threshold": pipeline_config.get("quality_threshold", 0.6),
        "db_session": db_session,
    })

    # Build the graph from config
    nodes = pipeline_config.get("nodes", [])
    agent_names = [
        n.get("agent_name", n) if isinstance(n, dict) else n
        for n in nodes
    ]
    include_publisher = "publisher" in agent_names

    # Use config-driven graph if custom config, else default content pipeline
    if nodes and all(isinstance(n, dict) for n in nodes):
        graph = build_pipeline_graph_from_config(pipeline_config)
    else:
        graph = build_content_pipeline_graph(include_publisher=include_publisher)

    # Compile and run
    compiled = graph.compile()

    # Emit pipeline START event
    await publish_agent_event(
        run_id=run_id,
        agent_name="orchestrator",
        event_type=AgentEventType.START,
        data={"topic": topic, "agents": agent_names},
    )
    await RedisAgentMemory.buffer_event(run_id, {
        "agent": "orchestrator",
        "event": "START",
        "data": {"topic": topic, "agents": agent_names},
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    try:
        final_state = await compiled.ainvoke(initial_state)
        final_state["status"] = "completed"

        # Emit pipeline COMPLETE event
        complete_data = {
            "total_tokens": final_state.get("total_tokens", 0),
            "quality_scores": final_state.get("quality_scores", {}),
            "agents_completed": list(final_state.get("agent_outputs", {}).keys()),
        }
        await publish_agent_event(
            run_id=run_id,
            agent_name="orchestrator",
            event_type=AgentEventType.COMPLETE,
            data=complete_data,
        )
        await RedisAgentMemory.buffer_event(run_id, {
            "agent": "orchestrator",
            "event": "COMPLETE",
            "data": complete_data,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

        logger.info(
            "pipeline_completed",
            run_id=run_id,
            total_tokens=final_state.get("total_tokens", 0),
            agents=list(final_state.get("agent_outputs", {}).keys()),
        )

        return final_state

    except Exception as exc:
        error_msg = f"Pipeline failed: {exc}"
        logger.error("pipeline_failed", run_id=run_id, error=error_msg)

        # Emit pipeline ERROR event
        error_data = {"error": error_msg, "traceback": traceback.format_exc()[-500:]}
        await publish_agent_event(
            run_id=run_id,
            agent_name="orchestrator",
            event_type=AgentEventType.ERROR,
            data=error_data,
        )
        await RedisAgentMemory.buffer_event(run_id, {
            "agent": "orchestrator",
            "event": "ERROR",
            "data": error_data,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

        initial_state["status"] = "failed"
        initial_state["errors"] = initial_state.get("errors", []) + [error_msg]
        raise


__all__ = [
    "PipelineState",
    "build_content_pipeline_graph",
    "build_pipeline_graph_from_config",
    "run_pipeline",
]
