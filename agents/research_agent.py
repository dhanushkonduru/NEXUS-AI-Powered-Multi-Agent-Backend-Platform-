"""
NEXUS Research Agent — Uses Tavily search to gather and synthesize
information on a given topic.

This is the first agent in the content pipeline. It:
1. Takes a topic/query from pipeline input
2. Searches the web using Tavily API
3. Extracts and ranks key insights
4. Produces a structured research brief for downstream agents

Output is stored in agent memory so the Writer Agent can consume it.
"""

from __future__ import annotations

import json
from typing import Any
from uuid import UUID

import structlog
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field

from agents.base_agent import BaseAgent
from core.config import get_settings

logger = structlog.get_logger(__name__)
settings = get_settings()


# ── Structured Output Schemas ────────────────────────────────────

class ResearchSource(BaseModel):
    """A single research source with extracted insights."""

    title: str = Field(..., description="Source article/page title")
    url: str = Field(..., description="Source URL")
    snippet: str = Field(..., description="Key excerpt from the source")
    relevance_score: float = Field(
        ..., ge=0, le=1, description="Relevance to the research topic (0-1)"
    )


class ResearchBrief(BaseModel):
    """Structured research output consumed by the Writer Agent."""

    topic: str = Field(..., description="The researched topic")
    summary: str = Field(
        ..., description="Executive summary of findings (2-3 paragraphs)"
    )
    key_insights: list[str] = Field(
        ..., description="Top 5-10 key insights extracted from sources"
    )
    sources: list[ResearchSource] = Field(
        ..., description="Ranked list of research sources"
    )
    suggested_outline: list[str] = Field(
        ..., description="Suggested article outline based on research"
    )
    statistics: list[str] = Field(
        default_factory=list,
        description="Notable statistics or data points found",
    )
    quality_score: float = Field(
        ..., ge=0, le=1,
        description="Self-assessed quality of the research (0-1)",
    )


# ── Research Agent ───────────────────────────────────────────────

class ResearchAgent(BaseAgent):
    """Researches a topic using Tavily search and LLM synthesis.

    Tools: Tavily Web Search
    Input: { "topic": str, "depth": "basic"|"advanced", "max_sources": int }
    Output: ResearchBrief (structured Pydantic model)
    """

    agent_id = "research"
    name = "Research Agent"
    description = (
        "Searches the web using Tavily API, extracts key insights, "
        "and produces a structured research brief for downstream agents."
    )
    version = "1.0.0"
    tools = ["tavily_search"]
    supported_models = ["gpt-4o", "gpt-4o-mini"]

    def __init__(self) -> None:
        super().__init__()
        self._llm: ChatOpenAI | None = None
        self._parser = PydanticOutputParser(pydantic_object=ResearchBrief)

    @property
    def llm(self) -> ChatOpenAI:
        """Lazy-initialized LLM client."""
        if self._llm is None:
            self._llm = ChatOpenAI(
                model=settings.openai_model,
                temperature=settings.openai_temperature,
                api_key=settings.openai_api_key,
                max_tokens=4096,
            )
        return self._llm

    def validate_input(self, input_data: dict[str, Any]) -> None:
        """Ensure required fields are present."""
        if not input_data.get("topic"):
            raise ValueError("Research Agent requires a 'topic' in input_data")

    async def execute(
        self,
        input_data: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """Run the research pipeline: search → synthesize → structure.

        Args:
            input_data: Must contain 'topic'. Optional: 'depth', 'max_sources'.
            context: Memory from prior agents (unused for Research Agent).

        Returns:
            ResearchBrief as a dict.
        """
        topic = input_data["topic"]
        depth = input_data.get("depth", "advanced")
        max_sources = input_data.get("max_sources", 10)

        self._logger.info("research_starting", topic=topic, depth=depth)

        # ── Step 1: Tavily Web Search ────────────────────────
        await self.emit_progress(
            run_id=input_data.get("_run_id", ""),
            message=f"Searching the web for: {topic}",
            data={"step": "search", "depth": depth},
        )

        search_results = await self._tavily_search(
            query=topic,
            depth=depth,
            max_results=max_sources,
        )

        self._logger.info(
            "search_completed",
            results_count=len(search_results),
        )

        # ── Step 2: LLM Synthesis ────────────────────────────
        await self.emit_progress(
            run_id=input_data.get("_run_id", ""),
            message=f"Synthesizing {len(search_results)} sources into research brief",
            data={"step": "synthesis", "source_count": len(search_results)},
        )

        research_brief = await self._synthesize(topic, search_results)

        # ── Step 3: Track token usage ────────────────────────
        self._metrics["tokens_used"] = research_brief.get("_tokens_used", 0)

        # Remove internal tracking field
        research_brief.pop("_tokens_used", None)

        self._logger.info(
            "research_completed",
            topic=topic,
            sources=len(research_brief.get("sources", [])),
            insights=len(research_brief.get("key_insights", [])),
            quality=research_brief.get("quality_score"),
        )

        return research_brief

    async def _tavily_search(
        self,
        query: str,
        depth: str = "advanced",
        max_results: int = 10,
    ) -> list[dict[str, Any]]:
        """Execute Tavily web search and return structured results.

        Falls back to mock results if TAVILY_API_KEY is not configured
        (useful for development/testing).
        """
        if not settings.tavily_api_key:
            self._logger.warning(
                "tavily_api_key_missing",
                message="Using mock search results. Set NEXUS_TAVILY_API_KEY for live search.",
            )
            return self._mock_search_results(query)

        try:
            from tavily import AsyncTavilyClient

            client = AsyncTavilyClient(api_key=settings.tavily_api_key)
            response = await client.search(
                query=query,
                search_depth=depth,
                max_results=max_results,
                include_raw_content=False,
                include_answer=True,
            )

            results = []
            for item in response.get("results", []):
                results.append({
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "content": item.get("content", ""),
                    "score": item.get("score", 0.0),
                })

            return results

        except Exception as exc:
            self._logger.error("tavily_search_failed", error=str(exc))
            raise

    async def _synthesize(
        self,
        topic: str,
        search_results: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Use LLM to synthesize search results into a structured ResearchBrief."""
        format_instructions = self._parser.get_format_instructions()

        sources_text = "\n\n".join(
            f"Source {i+1}: {r.get('title', 'Untitled')}\n"
            f"URL: {r.get('url', 'N/A')}\n"
            f"Content: {r.get('content', 'No content')}\n"
            f"Relevance Score: {r.get('score', 0)}"
            for i, r in enumerate(search_results)
        )

        system_prompt = (
            "You are an expert research analyst. Your job is to synthesize "
            "web search results into a comprehensive, well-structured research brief. "
            "Focus on accuracy, identify key trends, and extract actionable insights. "
            "Rate each source's relevance and provide a quality score for your overall research.\n\n"
            f"{format_instructions}"
        )

        user_prompt = (
            f"Research Topic: {topic}\n\n"
            f"Search Results ({len(search_results)} sources):\n"
            f"{sources_text}\n\n"
            "Synthesize these sources into a research brief. Include:\n"
            "1. A comprehensive executive summary (2-3 paragraphs)\n"
            "2. Top key insights (ranked by importance)\n"
            "3. All sources with relevance scores\n"
            "4. A suggested article outline\n"
            "5. Notable statistics or data points\n"
            "6. An honest self-assessment quality score"
        )

        response = await self.llm.ainvoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ])

        # Parse structured output
        content = response.content
        tokens_used = 0
        if hasattr(response, "response_metadata"):
            usage = response.response_metadata.get("token_usage", {})
            tokens_used = usage.get("total_tokens", 0)

        try:
            # Try parsing with Pydantic
            brief = self._parser.parse(content)
            result = brief.model_dump()
        except Exception:
            # Fallback: try extracting JSON from response
            self._logger.warning("pydantic_parse_failed", content_preview=content[:200])
            result = self._fallback_parse(content, topic, search_results)

        result["_tokens_used"] = tokens_used
        return result

    def _fallback_parse(
        self,
        content: str,
        topic: str,
        search_results: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Attempt to extract JSON from LLM response, or build a minimal brief."""
        # Try to find JSON block in response
        try:
            start = content.index("{")
            end = content.rindex("}") + 1
            return json.loads(content[start:end])
        except (ValueError, json.JSONDecodeError):
            pass

        # Build minimal brief from raw response
        return {
            "topic": topic,
            "summary": content[:1000],
            "key_insights": [content[i:i+200] for i in range(0, min(len(content), 1000), 200)],
            "sources": [
                {
                    "title": r.get("title", ""),
                    "url": r.get("url", ""),
                    "snippet": r.get("content", "")[:200],
                    "relevance_score": r.get("score", 0.5),
                }
                for r in search_results[:5]
            ],
            "suggested_outline": ["Introduction", "Key Findings", "Analysis", "Conclusion"],
            "statistics": [],
            "quality_score": 0.5,
        }

    @staticmethod
    def _mock_search_results(query: str) -> list[dict[str, Any]]:
        """Return mock search results for development/testing."""
        return [
            {
                "title": f"Comprehensive Analysis: {query}",
                "url": "https://example.com/analysis",
                "content": (
                    f"A detailed analysis of {query} reveals significant trends "
                    "in the industry. Recent studies show a 40% increase in adoption "
                    "rates, with experts predicting further growth."
                ),
                "score": 0.95,
            },
            {
                "title": f"Expert Perspectives on {query}",
                "url": "https://example.com/experts",
                "content": (
                    f"Leading researchers in {query} highlight three key areas: "
                    "technological advancement, regulatory frameworks, and societal impact. "
                    "Dr. Smith notes that 'we are at a critical juncture.'"
                ),
                "score": 0.88,
            },
            {
                "title": f"The Future Landscape of {query}",
                "url": "https://example.com/future",
                "content": (
                    f"Projections for {query} suggest a $50 billion market by 2030. "
                    "Key drivers include AI integration, cost reduction, and "
                    "increasing consumer demand for personalized solutions."
                ),
                "score": 0.82,
            },
            {
                "title": f"Case Studies in {query}",
                "url": "https://example.com/cases",
                "content": (
                    f"Three real-world implementations of {query} demonstrate "
                    "measurable outcomes: 30% efficiency gains, 25% cost reduction, "
                    "and improved user satisfaction scores."
                ),
                "score": 0.79,
            },
            {
                "title": f"Challenges and Opportunities in {query}",
                "url": "https://example.com/challenges",
                "content": (
                    f"While {query} presents enormous opportunities, several challenges "
                    "remain: data privacy concerns, workforce readiness, and the need "
                    "for robust governance frameworks."
                ),
                "score": 0.75,
            },
        ]

    def get_capability(self) -> dict[str, Any]:
        """Return capability info for the agent registry."""
        base = super().get_capability()
        base["input_schema"] = {
            "type": "object",
            "properties": {
                "topic": {"type": "string", "description": "Topic to research"},
                "depth": {
                    "type": "string",
                    "enum": ["basic", "advanced"],
                    "default": "advanced",
                },
                "max_sources": {
                    "type": "integer",
                    "default": 10,
                    "minimum": 1,
                    "maximum": 20,
                },
            },
            "required": ["topic"],
        }
        base["output_schema"] = ResearchBrief.model_json_schema()
        return base
