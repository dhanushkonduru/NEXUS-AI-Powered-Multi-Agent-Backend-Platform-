"""
NEXUS Writer Agent — Generates long-form content based on research output.

This is the second agent in the content pipeline. It:
1. Consumes the ResearchBrief from the Research Agent
2. Loads prior context from Redis agent memory
3. Generates a well-structured article using an LLM
4. Self-evaluates its output quality
5. Returns structured output for the SEO Agent

Design Decision: The Writer Agent uses LangChain's PydanticOutputParser
for structured outputs. If the LLM fails to produce valid JSON, we
fallback to extracting JSON from markdown code blocks or building a
minimal response.
"""

from __future__ import annotations

import json
import time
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


class ArticleOutput(BaseModel):
    """Structured output from the Writer Agent."""

    title: str = Field(
        ..., description="Compelling article title"
    )
    outline: list[str] = Field(
        ..., description="Section headings/outline of the article"
    )
    content: str = Field(
        ..., description="Full markdown article content (minimum 1000 words)"
    )
    word_count: int = Field(
        ..., ge=0, description="Total word count of the content"
    )
    key_takeaways: list[str] = Field(
        default_factory=list,
        description="3-5 key takeaways from the article",
    )
    quality_score: float = Field(
        ..., ge=0.0, le=1.0,
        description="Self-assessed quality of the writing (0.0-1.0)",
    )
    quality_reasoning: str = Field(
        ..., description="Explanation of the quality self-assessment"
    )


# ── Writer Agent ─────────────────────────────────────────────────


class WriterAgent(BaseAgent):
    """Generates long-form content based on research output.

    Consumes the Research Agent's structured brief and produces
    a well-crafted article with self-assessed quality scoring.

    Tools: None (pure LLM generation)
    Input: PipelineState containing research_output
    Output: ArticleOutput (structured Pydantic model)
    """

    agent_id = "writer"
    name = "Writer Agent"
    description = (
        "Generates compelling, well-structured long-form content "
        "based on research output from the Research Agent."
    )
    version = "1.0.0"
    tools: list[str] = []
    supported_models = ["gpt-4o", "gpt-4o-mini"]

    def __init__(self) -> None:
        super().__init__()
        self._llm: ChatOpenAI | None = None
        self._parser = PydanticOutputParser(pydantic_object=ArticleOutput)

    @property
    def llm(self) -> ChatOpenAI:
        """Lazy-initialized LLM client."""
        if self._llm is None:
            self._llm = ChatOpenAI(
                model=settings.openai_model,
                temperature=0.7,  # Slightly higher for creative writing
                api_key=settings.openai_api_key,
                max_tokens=8192,
            )
        return self._llm

    def validate_input(self, input_data: dict[str, Any]) -> None:
        """Ensure required research data is present."""
        if not input_data.get("topic"):
            raise ValueError("Writer Agent requires a 'topic' in input_data")

    async def execute(
        self,
        input_data: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """Generate a long-form article from research output.

        Args:
            input_data: Must contain 'topic'. Optional: 'min_word_count', 'style'.
            context: Memory from prior agents — expects research output.

        Returns:
            ArticleOutput as a dict.
        """
        topic = input_data["topic"]
        min_word_count = input_data.get("min_word_count", 1000)
        style = input_data.get("style", "professional")
        run_id = input_data.get("_run_id", "")

        self._logger.info(
            "writer_starting",
            topic=topic,
            style=style,
            min_words=min_word_count,
        )

        # ── Step 1: Extract research output from context ─────
        research_output = self._extract_research(context)

        await self.emit_progress(
            run_id=run_id,
            message=f"Writing article on: {topic}",
            data={
                "step": "writing",
                "research_sources": len(research_output.get("sources", [])),
                "style": style,
            },
        )

        # ── Step 2: Build the writing prompt ─────────────────
        format_instructions = self._parser.get_format_instructions()

        system_prompt = self._build_system_prompt(
            style=style,
            min_word_count=min_word_count,
            format_instructions=format_instructions,
        )

        user_prompt = self._build_user_prompt(
            topic=topic,
            research_output=research_output,
            min_word_count=min_word_count,
        )

        # ── Step 3: Generate article via LLM ─────────────────
        await self.emit_progress(
            run_id=run_id,
            message="Generating article content with LLM...",
            data={"step": "llm_generation"},
        )

        response = await self.llm.ainvoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ])

        # ── Step 4: Parse and validate output ────────────────
        content = response.content
        tokens_used = 0
        if hasattr(response, "response_metadata"):
            usage = response.response_metadata.get("token_usage", {})
            tokens_used = usage.get("total_tokens", 0)

        self._metrics["tokens_used"] = tokens_used

        try:
            article = self._parser.parse(content)
            result = article.model_dump()
        except Exception:
            self._logger.warning(
                "pydantic_parse_failed",
                content_preview=content[:200],
            )
            result = self._fallback_parse(content, topic)

        # ── Step 5: Validate word count meets minimum ────────
        actual_words = len(result.get("content", "").split())
        result["word_count"] = actual_words

        if actual_words < min_word_count * 0.7:
            # Penalize quality score if content is too short
            result["quality_score"] = min(result.get("quality_score", 0.5), 0.5)
            result["quality_reasoning"] = (
                f"Article is {actual_words} words, below the "
                f"{min_word_count} word minimum. {result.get('quality_reasoning', '')}"
            )

        self._logger.info(
            "writer_completed",
            topic=topic,
            word_count=actual_words,
            quality=result.get("quality_score"),
            tokens=tokens_used,
        )

        return result

    def _extract_research(self, context: dict[str, Any]) -> dict[str, Any]:
        """Extract research output from upstream agent context.

        Handles multiple formats: direct research output, nested under
        'Research Agent' key, or nested under 'research' key.
        """
        # Try common context key names
        for key in ["Research Agent", "research", "research_agent"]:
            if key in context:
                research = context[key]
                if isinstance(research, dict):
                    return research

        # If context itself looks like research output
        if "key_insights" in context or "summary" in context:
            return context

        # Return empty research if nothing found
        self._logger.warning(
            "no_research_context",
            available_keys=list(context.keys()),
        )
        return {
            "summary": "No prior research available.",
            "key_insights": [],
            "sources": [],
            "suggested_outline": [],
            "statistics": [],
        }

    def _build_system_prompt(
        self,
        style: str,
        min_word_count: int,
        format_instructions: str,
    ) -> str:
        """Build the system prompt for the Writer LLM."""
        return (
            f"You are an expert content writer with a {style} writing style. "
            f"Your task is to write a compelling, well-structured article based on "
            f"research data provided to you.\n\n"
            f"REQUIREMENTS:\n"
            f"1. Write at minimum {min_word_count} words\n"
            f"2. Use markdown formatting with headers, lists, and emphasis\n"
            f"3. Include an engaging introduction that hooks the reader\n"
            f"4. Organize content with clear section headers (## and ###)\n"
            f"5. Incorporate statistics and data points from research\n"
            f"6. Use direct quotes or references where appropriate\n"
            f"7. End with a strong conclusion and key takeaways\n"
            f"8. Write in a {style} tone that is authoritative yet accessible\n"
            f"9. Honestly self-assess your output quality (0.0-1.0)\n\n"
            f"Return ONLY valid JSON matching this schema:\n"
            f"{format_instructions}"
        )

    def _build_user_prompt(
        self,
        topic: str,
        research_output: dict[str, Any],
        min_word_count: int,
    ) -> str:
        """Build the user prompt with research context."""
        # Format research data
        summary = research_output.get("summary", "No summary available.")
        insights = research_output.get("key_insights", [])
        sources = research_output.get("sources", [])
        outline = research_output.get("suggested_outline", [])
        stats = research_output.get("statistics", [])

        insights_text = "\n".join(f"  - {i}" for i in insights) if insights else "  None available."
        sources_text = "\n".join(
            f"  - {s.get('title', 'Untitled')} ({s.get('url', 'no URL')}): "
            f"{s.get('snippet', s.get('content', ''))[:200]}"
            for s in sources
        ) if sources else "  None available."
        outline_text = "\n".join(f"  {i+1}. {o}" for i, o in enumerate(outline)) if outline else "  Use your judgment."
        stats_text = "\n".join(f"  - {s}" for s in stats) if stats else "  None available."

        return (
            f"Write a comprehensive article about: **{topic}**\n\n"
            f"Minimum word count: {min_word_count}\n\n"
            f"## Research Summary\n{summary}\n\n"
            f"## Key Insights\n{insights_text}\n\n"
            f"## Sources\n{sources_text}\n\n"
            f"## Suggested Outline\n{outline_text}\n\n"
            f"## Statistics & Data Points\n{stats_text}\n\n"
            f"Write the full article now. Make it engaging, well-researched, "
            f"and at least {min_word_count} words. Use the research data extensively."
        )

    def _fallback_parse(
        self,
        content: str,
        topic: str,
    ) -> dict[str, Any]:
        """Attempt to extract JSON from LLM response, or build a minimal article."""
        # Try to find JSON block in response
        try:
            # Check for ```json blocks
            if "```json" in content:
                start = content.index("```json") + 7
                end = content.index("```", start)
                return json.loads(content[start:end].strip())
        except (ValueError, json.JSONDecodeError):
            pass

        # Try raw JSON extraction
        try:
            start = content.index("{")
            end = content.rindex("}") + 1
            return json.loads(content[start:end])
        except (ValueError, json.JSONDecodeError):
            pass

        # Build minimal article from raw response
        words = content.split()
        return {
            "title": f"Article: {topic}",
            "outline": ["Introduction", "Main Content", "Conclusion"],
            "content": content,
            "word_count": len(words),
            "key_takeaways": [content[:200]],
            "quality_score": 0.4,
            "quality_reasoning": (
                "Output could not be parsed as structured JSON. "
                "Raw LLM output used as article content."
            ),
        }

    def get_capability(self) -> dict[str, Any]:
        """Return capability info for the agent registry."""
        base = super().get_capability()
        base["input_schema"] = {
            "type": "object",
            "properties": {
                "topic": {"type": "string", "description": "Article topic"},
                "min_word_count": {
                    "type": "integer",
                    "default": 1000,
                    "minimum": 300,
                    "maximum": 5000,
                    "description": "Minimum word count for the article",
                },
                "style": {
                    "type": "string",
                    "enum": ["professional", "casual", "academic", "conversational"],
                    "default": "professional",
                    "description": "Writing style/tone",
                },
            },
            "required": ["topic"],
        }
        base["output_schema"] = ArticleOutput.model_json_schema()
        return base
