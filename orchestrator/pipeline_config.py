"""
NEXUS Pipeline Configuration — Pydantic models for pipeline DAG definitions.

Provides:
- PipelineConfig: Full pipeline configuration including agent ordering,
  execution mode, quality thresholds, retry limits, and output destinations.
- Default pipeline templates for common use cases.
- DAG validation utilities.

Design Decision: PipelineConfig is a Pydantic model (not ORM) so it can be
used for both request validation and JSON serialization into Pipeline.config_json.
"""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, model_validator


class AgentNodeConfig(BaseModel):
    """Configuration for a single agent node within a pipeline DAG.

    Each node references a registered agent by name and can specify
    dependencies (for ordering), custom parameters, and retry overrides.
    """

    agent_name: str = Field(
        ..., description="Registered agent identifier (e.g., 'research', 'writer')"
    )
    depends_on: list[str] = Field(
        default_factory=list,
        description="Agent names this node must wait for before executing",
    )
    params: dict[str, Any] = Field(
        default_factory=dict,
        description="Agent-specific parameters (merged into input_data)",
    )
    max_retries: int | None = Field(
        None,
        ge=0,
        le=5,
        description="Override the pipeline-level max_retries for this agent",
    )
    timeout_seconds: int | None = Field(
        None,
        ge=10,
        le=600,
        description="Override the pipeline-level timeout for this agent",
    )


class PipelineConfig(BaseModel):
    """Full pipeline configuration defining a DAG of agent steps.

    The config is stored as JSONB in the Pipeline table and loaded
    by the orchestrator to build a LangGraph StateGraph.

    Attributes:
        name: Human-readable pipeline name.
        description: What this pipeline does.
        agents: Ordered list of agent names (simplified) — for quick reference.
        nodes: Full agent node configurations with dependencies and params.
        execution_mode: 'sequential' or 'parallel' default execution strategy.
        quality_threshold: Minimum quality score (0-1) to proceed to next agent.
        max_retries: Maximum retry attempts per agent step.
        timeout_seconds: Maximum time for the entire pipeline run.
        output_destination: Where to deliver the final output.
        webhook_url: URL for webhook delivery (required if output_destination='webhook').
    """

    name: str = Field(
        ..., min_length=1, max_length=200, description="Pipeline name"
    )
    description: str = Field(
        default="", max_length=2000, description="Pipeline description"
    )
    agents: list[str] = Field(
        default_factory=list,
        description="Ordered list of agent names (auto-populated from nodes if empty)",
    )
    nodes: list[AgentNodeConfig] = Field(
        default_factory=list,
        description="Full agent node configurations",
    )
    execution_mode: Literal["sequential", "parallel"] = Field(
        default="sequential",
        description="Default execution strategy for the pipeline",
    )
    quality_threshold: float = Field(
        default=0.6,
        ge=0.0,
        le=1.0,
        description="Minimum quality score to proceed (agents scoring below this retry)",
    )
    max_retries: int = Field(
        default=2,
        ge=0,
        le=5,
        description="Maximum retry attempts per agent when quality is below threshold",
    )
    timeout_seconds: int = Field(
        default=300,
        ge=30,
        le=1800,
        description="Maximum time for the entire pipeline run (seconds)",
    )
    output_destination: Literal["api", "notion", "webhook"] = Field(
        default="api",
        description="Where to deliver the final output",
    )
    webhook_url: Optional[str] = Field(
        default=None,
        description="Webhook URL for output delivery (required if destination='webhook')",
    )

    @model_validator(mode="after")
    def _validate_config(self) -> "PipelineConfig":
        """Validate the pipeline config after construction."""
        # Auto-populate agents list from nodes if not provided
        if not self.agents and self.nodes:
            self.agents = [node.agent_name for node in self.nodes]

        # Auto-populate nodes from agents list if nodes not provided
        if self.agents and not self.nodes:
            prev_agent: str | None = None
            for agent_name in self.agents:
                depends = [prev_agent] if prev_agent else []
                self.nodes.append(
                    AgentNodeConfig(agent_name=agent_name, depends_on=depends)
                )
                prev_agent = agent_name

        # Validate webhook_url when destination is 'webhook'
        if self.output_destination == "webhook" and not self.webhook_url:
            raise ValueError(
                "webhook_url is required when output_destination is 'webhook'"
            )

        return self


# ── Default Pipeline Templates ───────────────────────────────────


CONTENT_PIPELINE = PipelineConfig(
    name="Content Pipeline",
    description=(
        "End-to-end content generation: Research → Write → SEO Optimize → Publish. "
        "Autonomous research, article writing, SEO optimization, and delivery."
    ),
    agents=["research", "writer", "seo"],
    nodes=[
        AgentNodeConfig(
            agent_name="research",
            depends_on=[],
            params={"depth": "advanced", "max_sources": 10},
        ),
        AgentNodeConfig(
            agent_name="writer",
            depends_on=["research"],
            params={"min_word_count": 1000, "style": "professional"},
        ),
        AgentNodeConfig(
            agent_name="seo",
            depends_on=["writer"],
            params={"target_keywords_count": 5},
        ),
    ],
    quality_threshold=0.6,
    max_retries=2,
)

FULL_CONTENT_PIPELINE = PipelineConfig(
    name="Full Content Pipeline",
    description=(
        "Complete content pipeline including publishing to Notion. "
        "Research → Write → SEO → Publish."
    ),
    agents=["research", "writer", "seo", "publisher"],
    nodes=[
        AgentNodeConfig(
            agent_name="research",
            depends_on=[],
            params={"depth": "advanced", "max_sources": 10},
        ),
        AgentNodeConfig(
            agent_name="writer",
            depends_on=["research"],
            params={"min_word_count": 1500, "style": "professional"},
        ),
        AgentNodeConfig(
            agent_name="seo",
            depends_on=["writer"],
            params={"target_keywords_count": 5},
        ),
        AgentNodeConfig(
            agent_name="publisher",
            depends_on=["seo"],
            params={"platform": "notion"},
        ),
    ],
    quality_threshold=0.6,
    max_retries=2,
    output_destination="api",
)

RESEARCH_ONLY_PIPELINE = PipelineConfig(
    name="Research Only",
    description="Quick research brief on a given topic.",
    agents=["research"],
    nodes=[
        AgentNodeConfig(
            agent_name="research",
            depends_on=[],
            params={"depth": "advanced", "max_sources": 10},
        ),
    ],
    quality_threshold=0.5,
    max_retries=1,
)


PIPELINE_TEMPLATES: dict[str, PipelineConfig] = {
    "content": CONTENT_PIPELINE,
    "full_content": FULL_CONTENT_PIPELINE,
    "research_only": RESEARCH_ONLY_PIPELINE,
}


def validate_pipeline_config(config: dict[str, Any]) -> list[str]:
    """Validate a raw pipeline configuration dict.

    Returns a list of validation errors (empty list = valid).
    """
    errors: list[str] = []
    nodes = config.get("nodes", [])

    if not nodes:
        errors.append("Pipeline must have at least one node")
        return errors

    # Check for unique agent names
    agent_names = [n.get("agent_name") for n in nodes]
    if len(agent_names) != len(set(agent_names)):
        errors.append("Duplicate agent names in pipeline config")

    # Check dependencies reference existing agents
    for node in nodes:
        for dep in node.get("depends_on", []):
            if dep not in agent_names:
                errors.append(
                    f"Agent '{node['agent_name']}' depends on unknown agent '{dep}'"
                )

    # Check for cycles (DFS)
    visited: set[str] = set()
    rec_stack: set[str] = set()

    def has_cycle(name: str) -> bool:
        visited.add(name)
        rec_stack.add(name)
        node = next((n for n in nodes if n.get("agent_name") == name), None)
        if node:
            for dep in node.get("depends_on", []):
                if dep not in visited:
                    if has_cycle(dep):
                        return True
                elif dep in rec_stack:
                    return True
        rec_stack.discard(name)
        return False

    for name in agent_names:
        if name not in visited:
            if has_cycle(name):
                errors.append("Pipeline config contains a cycle")
                break

    # Check quality threshold
    threshold = config.get("quality_threshold", 0.6)
    if not 0 <= threshold <= 1:
        errors.append("quality_threshold must be between 0 and 1")

    return errors


__all__ = [
    "AgentNodeConfig",
    "PipelineConfig",
    "PIPELINE_TEMPLATES",
    "validate_pipeline_config",
]
