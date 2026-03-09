"""
NEXUS SEO Agent — Optimizes content for search engines.

This is the third agent in the content pipeline. It:
1. Consumes the Writer Agent's article output
2. Analyzes keyword density, readability, and SEO factors
3. Generates an SEO-optimized version with meta tags, keywords, and JSON-LD
4. Self-evaluates its optimization quality

Design Decision: The SEO Agent uses LangChain tool definitions for
keyword analysis, meta tag suggestion, and readability scoring. These
tools run locally (no external API) and feed their results as context
into the final LLM optimization call.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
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


class SEOOutput(BaseModel):
    """Structured output from the SEO Agent."""

    optimized_title: str = Field(
        ..., max_length=70,
        description="SEO-optimized title (max 60 characters ideal)",
    )
    meta_description: str = Field(
        ..., max_length=170,
        description="Meta description for search results (max 155 characters ideal)",
    )
    target_keywords: list[str] = Field(
        ..., description="5 target keywords naturally woven into content",
    )
    optimized_content: str = Field(
        ..., description="SEO-optimized markdown content",
    )
    seo_score: float = Field(
        ..., ge=0.0, le=1.0,
        description="Overall SEO optimization score (0-1)",
    )
    readability_score: float = Field(
        ..., ge=0.0, le=1.0,
        description="Readability score based on Flesch-Kincaid (0-1, higher=more readable)",
    )
    keyword_density: dict[str, float] = Field(
        default_factory=dict,
        description="Keyword density percentages for target keywords",
    )
    json_ld_schema: dict[str, Any] = Field(
        default_factory=dict,
        description="JSON-LD structured data schema (Article type)",
    )
    internal_link_suggestions: list[str] = Field(
        default_factory=list,
        description="Suggested internal link anchor texts and topics",
    )
    improvement_suggestions: list[str] = Field(
        default_factory=list,
        description="Specific suggestions for further SEO improvement",
    )
    quality_score: float = Field(
        ..., ge=0.0, le=1.0,
        description="Self-assessed quality of the SEO optimization (0-1)",
    )
    quality_reasoning: str = Field(
        ..., description="Explanation of the quality self-assessment",
    )


# ── SEO Tool Functions ──────────────────────────────────────────


def analyze_keyword_density(content: str, target_keywords: list[str] | None = None) -> dict[str, Any]:
    """Analyze keyword density in the content.

    Returns keyword frequency stats for automatic keyword extraction
    and/or target keyword density analysis.

    Args:
        content: Article content to analyze.
        target_keywords: Optional specific keywords to check density for.

    Returns:
        Dict with word_count, top_keywords, and target_keyword_densities.
    """
    # Clean and tokenize
    words = re.findall(r'\b[a-z]+\b', content.lower())
    word_count = len(words)

    if word_count == 0:
        return {
            "word_count": 0,
            "top_keywords": [],
            "target_densities": {},
        }

    # Count single words (unigrams)
    word_freq = Counter(words)

    # Remove common stop words
    stop_words = {
        "the", "a", "an", "and", "or", "but", "in", "on", "at", "to",
        "for", "of", "with", "by", "from", "is", "are", "was", "were",
        "be", "been", "being", "have", "has", "had", "do", "does",
        "did", "will", "would", "could", "should", "may", "might",
        "can", "shall", "this", "that", "these", "those", "it", "its",
        "they", "them", "their", "we", "our", "you", "your", "he",
        "she", "his", "her", "not", "no", "as", "if", "than", "more",
        "also", "about", "into", "through", "just", "over", "such",
    }
    filtered_freq = {
        word: count for word, count in word_freq.items()
        if word not in stop_words and len(word) > 2
    }

    # Top keywords by frequency
    top_keywords = sorted(
        filtered_freq.items(), key=lambda x: x[1], reverse=True
    )[:20]

    # Count bigrams (two-word phrases)
    bigrams = [f"{words[i]} {words[i+1]}" for i in range(len(words) - 1)]
    bigram_freq = Counter(bigrams)
    top_bigrams = sorted(
        bigram_freq.items(), key=lambda x: x[1], reverse=True
    )[:10]

    # Target keyword densities
    target_densities = {}
    if target_keywords:
        for kw in target_keywords:
            kw_lower = kw.lower()
            count = content.lower().count(kw_lower)
            kw_word_count = len(kw_lower.split())
            total_phrases = max(word_count - kw_word_count + 1, 1)
            density = (count / total_phrases) * 100
            target_densities[kw] = round(density, 2)

    return {
        "word_count": word_count,
        "top_keywords": [{"word": w, "count": c, "density": round(c / word_count * 100, 2)} for w, c in top_keywords],
        "top_bigrams": [{"phrase": p, "count": c} for p, c in top_bigrams],
        "target_densities": target_densities,
    }


def suggest_meta_tags(title: str, content: str) -> dict[str, Any]:
    """Generate meta tag suggestions based on title and content.

    Returns suggested meta title, description, and keywords
    based on content analysis.
    """
    # Extract first meaningful paragraph for description seed
    paragraphs = [p.strip() for p in content.split("\n\n") if len(p.strip()) > 50]
    first_paragraph = paragraphs[0] if paragraphs else content[:300]

    # Clean markdown from first paragraph
    clean_text = re.sub(r'[#*`\[\]()]', '', first_paragraph)
    clean_text = re.sub(r'\s+', ' ', clean_text).strip()

    # Suggested meta title (truncated to 60 chars)
    meta_title = title[:57] + "..." if len(title) > 60 else title

    # Suggested meta description (truncated to 155 chars)
    if len(clean_text) > 155:
        meta_description = clean_text[:152] + "..."
    else:
        meta_description = clean_text

    # Extract suggested keywords from content
    keyword_analysis = analyze_keyword_density(content)
    suggested_keywords = [
        kw["word"] for kw in keyword_analysis.get("top_keywords", [])[:10]
    ]

    return {
        "meta_title": meta_title,
        "meta_description": meta_description,
        "suggested_keywords": suggested_keywords,
        "title_length": len(title),
        "description_length": len(meta_description),
        "title_ok": len(title) <= 60,
        "description_ok": len(meta_description) <= 155,
    }


def score_readability(content: str) -> dict[str, Any]:
    """Calculate readability scores using Flesch-Kincaid metrics.

    Returns:
        Dict with Flesch Reading Ease score, grade level, and assessment.
    """
    # Clean markdown formatting
    clean = re.sub(r'[#*`\[\]()>-]', '', content)
    clean = re.sub(r'\s+', ' ', clean).strip()

    # Count sentences (approximation)
    sentences = re.split(r'[.!?]+', clean)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 3]
    num_sentences = max(len(sentences), 1)

    # Count words
    words = clean.split()
    num_words = max(len(words), 1)

    # Count syllables (approximation)
    def count_syllables(word: str) -> int:
        word = word.lower()
        if len(word) <= 2:
            return 1
        vowels = "aeiouy"
        count = 0
        prev_vowel = False
        for char in word:
            is_vowel = char in vowels
            if is_vowel and not prev_vowel:
                count += 1
            prev_vowel = is_vowel
        if word.endswith("e") and count > 1:
            count -= 1
        return max(count, 1)

    total_syllables = sum(count_syllables(w) for w in words)

    # Flesch Reading Ease
    flesch_score = (
        206.835
        - 1.015 * (num_words / num_sentences)
        - 84.6 * (total_syllables / num_words)
    )
    flesch_score = max(0, min(100, flesch_score))

    # Flesch-Kincaid Grade Level
    grade_level = (
        0.39 * (num_words / num_sentences)
        + 11.8 * (total_syllables / num_words)
        - 15.59
    )
    grade_level = max(0, grade_level)

    # Assessment
    if flesch_score >= 80:
        assessment = "Very Easy — suitable for 6th grade"
    elif flesch_score >= 70:
        assessment = "Easy — suitable for 7th grade"
    elif flesch_score >= 60:
        assessment = "Standard — suitable for 8th-9th grade"
    elif flesch_score >= 50:
        assessment = "Fairly Difficult — suitable for 10th-12th grade"
    elif flesch_score >= 30:
        assessment = "Difficult — college level"
    else:
        assessment = "Very Difficult — graduate level"

    # Average sentence length and word length
    avg_sentence_length = num_words / num_sentences
    avg_word_length = sum(len(w) for w in words) / num_words

    return {
        "flesch_reading_ease": round(flesch_score, 1),
        "flesch_kincaid_grade": round(grade_level, 1),
        "assessment": assessment,
        "num_sentences": num_sentences,
        "num_words": num_words,
        "num_syllables": total_syllables,
        "avg_sentence_length": round(avg_sentence_length, 1),
        "avg_word_length": round(avg_word_length, 1),
        "readability_normalized": round(flesch_score / 100, 2),
    }


# ── SEO Agent ────────────────────────────────────────────────────


class SEOAgent(BaseAgent):
    """Optimizes content for search engines.

    Uses local analysis tools (keyword density, readability, meta tags)
    combined with LLM optimization to produce SEO-enhanced content.

    Tools: analyze_keyword_density, suggest_meta_tags, score_readability
    Input: PipelineState containing writer_output
    Output: SEOOutput (structured Pydantic model)
    """

    agent_id = "seo"
    name = "SEO Agent"
    description = (
        "Optimizes content for search engines by analyzing keyword density, "
        "readability, and generating meta tags, JSON-LD schema, and "
        "SEO-improved content."
    )
    version = "1.0.0"
    tools = ["analyze_keyword_density", "suggest_meta_tags", "score_readability"]
    supported_models = ["gpt-4o", "gpt-4o-mini"]

    def __init__(self) -> None:
        super().__init__()
        self._llm: ChatOpenAI | None = None
        self._parser = PydanticOutputParser(pydantic_object=SEOOutput)

    @property
    def llm(self) -> ChatOpenAI:
        """Lazy-initialized LLM client."""
        if self._llm is None:
            self._llm = ChatOpenAI(
                model=settings.openai_model,
                temperature=0.3,  # Low temperature for precise optimization
                api_key=settings.openai_api_key,
                max_tokens=8192,
            )
        return self._llm

    def validate_input(self, input_data: dict[str, Any]) -> None:
        """Ensure required data is present."""
        if not input_data.get("topic"):
            raise ValueError("SEO Agent requires a 'topic' in input_data")

    async def execute(
        self,
        input_data: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """Optimize content for SEO.

        Args:
            input_data: Must contain 'topic'. Optional: 'target_keywords_count'.
            context: Memory from prior agents — expects writer output.

        Returns:
            SEOOutput as a dict.
        """
        topic = input_data["topic"]
        target_keywords_count = input_data.get("target_keywords_count", 5)
        run_id = input_data.get("_run_id", "")

        self._logger.info("seo_starting", topic=topic)

        # ── Step 1: Extract writer output from context ───────
        writer_output = self._extract_writer_output(context)
        article_content = writer_output.get("content", "")
        article_title = writer_output.get("title", topic)

        # ── Step 2: Run analysis tools ───────────────────────
        await self.emit_progress(
            run_id=run_id,
            message="Analyzing keyword density...",
            data={"step": "keyword_analysis"},
        )
        keyword_analysis = analyze_keyword_density(article_content)

        await self.emit_progress(
            run_id=run_id,
            message="Generating meta tag suggestions...",
            data={"step": "meta_tags"},
        )
        meta_suggestions = suggest_meta_tags(article_title, article_content)

        await self.emit_progress(
            run_id=run_id,
            message="Scoring readability...",
            data={"step": "readability"},
        )
        readability = score_readability(article_content)

        # ── Step 3: LLM-powered SEO optimization ────────────
        await self.emit_progress(
            run_id=run_id,
            message="Applying SEO optimizations with LLM...",
            data={"step": "llm_optimization"},
        )

        format_instructions = self._parser.get_format_instructions()

        system_prompt = self._build_system_prompt(format_instructions)
        user_prompt = self._build_user_prompt(
            topic=topic,
            article_title=article_title,
            article_content=article_content,
            keyword_analysis=keyword_analysis,
            meta_suggestions=meta_suggestions,
            readability=readability,
            target_keywords_count=target_keywords_count,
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
            seo_output = self._parser.parse(content)
            result = seo_output.model_dump()
        except Exception:
            self._logger.warning(
                "pydantic_parse_failed",
                content_preview=content[:200],
            )
            result = self._fallback_parse(
                content, topic, article_title, article_content,
                keyword_analysis, meta_suggestions, readability,
            )

        # ── Step 5: Enrich with tool data ────────────────────
        result["keyword_density"] = {
            kw["word"]: kw["density"]
            for kw in keyword_analysis.get("top_keywords", [])[:10]
        }
        result["readability_score"] = readability.get("readability_normalized", 0.5)

        self._logger.info(
            "seo_completed",
            topic=topic,
            seo_score=result.get("seo_score"),
            readability=result.get("readability_score"),
            tokens=tokens_used,
        )

        return result

    def _extract_writer_output(self, context: dict[str, Any]) -> dict[str, Any]:
        """Extract writer output from upstream agent context."""
        for key in ["Writer Agent", "writer", "writer_agent"]:
            if key in context:
                writer = context[key]
                if isinstance(writer, dict):
                    return writer

        # If context itself looks like writer output
        if "content" in context and "title" in context:
            return context

        self._logger.warning(
            "no_writer_context",
            available_keys=list(context.keys()),
        )
        return {
            "title": "Untitled Article",
            "content": "No content available for SEO optimization.",
            "outline": [],
            "word_count": 0,
        }

    def _build_system_prompt(self, format_instructions: str) -> str:
        """Build the system prompt for SEO optimization."""
        return (
            "You are an expert SEO specialist and content optimizer. "
            "Your task is to optimize an article for search engines while "
            "maintaining readability and engagement.\n\n"
            "REQUIREMENTS:\n"
            "1. Create an SEO-optimized title (max 60 characters)\n"
            "2. Write a compelling meta description (max 155 characters)\n"
            "3. Identify 5 target keywords and naturally weave them into content\n"
            "4. Optimize heading structure (H1, H2, H3 hierarchy)\n"
            "5. Suggest internal link anchor texts\n"
            "6. Generate a JSON-LD Article schema\n"
            "7. Score the overall SEO quality (0.0-1.0)\n"
            "8. Maintain the original content's voice and quality\n"
            "9. Add structured data that search engines can parse\n\n"
            "Return ONLY valid JSON matching this schema:\n"
            f"{format_instructions}"
        )

    def _build_user_prompt(
        self,
        topic: str,
        article_title: str,
        article_content: str,
        keyword_analysis: dict[str, Any],
        meta_suggestions: dict[str, Any],
        readability: dict[str, Any],
        target_keywords_count: int,
    ) -> str:
        """Build the user prompt with article and analysis data."""
        top_keywords = keyword_analysis.get("top_keywords", [])[:15]
        keywords_text = "\n".join(
            f"  - '{kw['word']}': {kw['count']} occurrences ({kw['density']}%)"
            for kw in top_keywords
        )

        top_bigrams = keyword_analysis.get("top_bigrams", [])[:8]
        bigrams_text = "\n".join(
            f"  - '{bg['phrase']}': {bg['count']} occurrences"
            for bg in top_bigrams
        )

        return (
            f"## Article to Optimize\n"
            f"Topic: {topic}\n"
            f"Title: {article_title}\n"
            f"Word Count: {keyword_analysis.get('word_count', 0)}\n\n"
            f"### Content\n{article_content[:6000]}\n\n"
            f"## Keyword Analysis\n"
            f"Top keywords:\n{keywords_text}\n\n"
            f"Top phrases:\n{bigrams_text}\n\n"
            f"## Meta Tag Analysis\n"
            f"Current title length: {meta_suggestions.get('title_length', 0)} chars "
            f"({'OK' if meta_suggestions.get('title_ok') else 'TOO LONG'})\n"
            f"Suggested meta description: {meta_suggestions.get('meta_description', '')}\n\n"
            f"## Readability\n"
            f"Flesch Reading Ease: {readability.get('flesch_reading_ease', 0)}/100\n"
            f"Grade Level: {readability.get('flesch_kincaid_grade', 0)}\n"
            f"Assessment: {readability.get('assessment', 'Unknown')}\n"
            f"Avg sentence length: {readability.get('avg_sentence_length', 0)} words\n\n"
            f"TASK:\n"
            f"1. Select the {target_keywords_count} best target keywords for '{topic}'\n"
            f"2. Optimize the title for SEO (max 60 chars)\n"
            f"3. Write a meta description (max 155 chars)\n"
            f"4. Rewrite the content with keywords naturally integrated\n"
            f"5. Add proper heading hierarchy\n"
            f"6. Generate JSON-LD Article structured data\n"
            f"7. Suggest internal link opportunities\n"
            f"8. Score the SEO optimization\n"
        )

    def _fallback_parse(
        self,
        content: str,
        topic: str,
        article_title: str,
        article_content: str,
        keyword_analysis: dict[str, Any],
        meta_suggestions: dict[str, Any],
        readability: dict[str, Any],
    ) -> dict[str, Any]:
        """Fallback parsing for SEO output."""
        # Try JSON extraction
        try:
            if "```json" in content:
                start = content.index("```json") + 7
                end = content.index("```", start)
                return json.loads(content[start:end].strip())
        except (ValueError, json.JSONDecodeError):
            pass

        try:
            start = content.index("{")
            end = content.rindex("}") + 1
            return json.loads(content[start:end])
        except (ValueError, json.JSONDecodeError):
            pass

        # Build minimal SEO output from analysis tools
        top_kws = [kw["word"] for kw in keyword_analysis.get("top_keywords", [])[:5]]
        return {
            "optimized_title": article_title[:60],
            "meta_description": meta_suggestions.get("meta_description", topic)[:155],
            "target_keywords": top_kws,
            "optimized_content": article_content,
            "seo_score": 0.4,
            "readability_score": readability.get("readability_normalized", 0.5),
            "keyword_density": {},
            "json_ld_schema": self._build_default_json_ld(article_title, topic),
            "internal_link_suggestions": [],
            "improvement_suggestions": [
                "Manual SEO review recommended — LLM output could not be parsed."
            ],
            "quality_score": 0.3,
            "quality_reasoning": (
                "Output could not be parsed as structured JSON. "
                "Minimal SEO optimizations applied from tool analysis."
            ),
        }

    @staticmethod
    def _build_default_json_ld(title: str, topic: str) -> dict[str, Any]:
        """Build a default JSON-LD Article schema."""
        return {
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": title,
            "description": f"An in-depth article about {topic}",
            "author": {
                "@type": "Organization",
                "name": "NEXUS Content Pipeline",
            },
            "publisher": {
                "@type": "Organization",
                "name": "NEXUS",
            },
            "mainEntityOfPage": {
                "@type": "WebPage",
            },
        }

    def get_capability(self) -> dict[str, Any]:
        """Return capability info for the agent registry."""
        base = super().get_capability()
        base["input_schema"] = {
            "type": "object",
            "properties": {
                "topic": {"type": "string", "description": "Content topic"},
                "target_keywords_count": {
                    "type": "integer",
                    "default": 5,
                    "minimum": 3,
                    "maximum": 10,
                    "description": "Number of target keywords to optimize for",
                },
            },
            "required": ["topic"],
        }
        base["output_schema"] = SEOOutput.model_json_schema()
        return base
