"""
NEXUS Publisher Agent — Delivers final pipeline output to target destinations.

Production-ready with 3 delivery modes:
1. API (default): Final output stored in PipelineRun.final_output JSONB
2. Notion: Creates a richly formatted page in a Notion database
3. Webhook: POSTs JSON with HMAC-SHA256 signature + retry with backoff

Design Decision: The Publisher is the terminal agent in the pipeline.
It doesn't use LLM calls — it's a pure integration agent that
formats and delivers the SEO-optimized content to its destination.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import re
import time
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

import httpx
import structlog

from agents.base_agent import BaseAgent
from core.config import get_settings

logger = structlog.get_logger(__name__)
settings = get_settings()


class PublisherAgent(BaseAgent):
    """Delivers final pipeline output to configured destinations.

    Supported destinations:
    - api: No-op — output is available via GET /runs/{id}
    - webhook: POST to a URL with HMAC-SHA256 signature + 3x retry
    - notion: Create a richly formatted page in a Notion database

    Tools: HTTP client (httpx), Notion SDK
    Input: PipelineState containing seo_output or writer_output
    Output: Delivery confirmation with destination details
    """

    agent_id = "publisher"
    name = "Publisher Agent"
    description = (
        "Delivers final pipeline output to configured destinations: "
        "API response, Notion page, or webhook endpoint."
    )
    version = "1.0.0"
    tools = ["http_client", "notion_sdk"]
    supported_models: list[str] = []  # No LLM required

    def validate_input(self, input_data: dict[str, Any]) -> None:
        """Ensure required fields are present."""
        if not input_data.get("topic"):
            raise ValueError("Publisher Agent requires a 'topic' in input_data")

    async def execute(
        self,
        input_data: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """Deliver the final output to the configured destination.

        Args:
            input_data: Must contain 'topic'. Optional: 'platform', 'webhook_url'.
            context: Memory from prior agents — expects SEO or writer output.

        Returns:
            Delivery confirmation dict.
        """
        topic = input_data["topic"]
        platform = input_data.get("platform", "api")
        webhook_url = input_data.get("webhook_url")
        webhook_secret = input_data.get("webhook_secret")
        run_id = input_data.get("_run_id", "")

        self._logger.info("publisher_starting", topic=topic, platform=platform)

        # ── Extract final content from context ───────────────
        final_output = self._extract_final_output(context)

        await self.emit_progress(
            run_id=run_id,
            message=f"Publishing to: {platform}",
            data={"step": "publishing", "platform": platform},
        )

        # ── Dispatch to appropriate publisher ─────────────────
        if platform == "webhook" and webhook_url:
            result = await self._publish_webhook(
                webhook_url=webhook_url,
                webhook_secret=webhook_secret or settings.secret_key,
                payload=final_output,
                topic=topic,
                run_id=str(run_id),
            )
        elif platform == "notion":
            result = await self._publish_notion(
                content=final_output,
                topic=topic,
            )
        else:
            # Default: API — no delivery needed, data is in DB
            result = self._publish_api(final_output, topic)

        self._logger.info(
            "publisher_completed",
            platform=platform,
            success=result.get("success", False),
        )

        return result

    def _extract_final_output(self, context: dict[str, Any]) -> dict[str, Any]:
        """Extract the final content from upstream agents.

        Prefers SEO-optimized content, falls back to writer output,
        then research output.
        """
        # Priority: SEO → Writer → Research
        for key in ["SEO Agent", "seo", "seo_agent"]:
            if key in context and isinstance(context[key], dict):
                return context[key]

        for key in ["Writer Agent", "writer", "writer_agent"]:
            if key in context and isinstance(context[key], dict):
                return context[key]

        for key in ["Research Agent", "research", "research_agent"]:
            if key in context and isinstance(context[key], dict):
                return context[key]

        return context

    # ── DESTINATION 1: API ────────────────────────────────────────

    def _publish_api(
        self,
        content: dict[str, Any],
        topic: str,
    ) -> dict[str, Any]:
        """API destination — content is already stored in DB via GET /api/runs/{run_id}."""
        return {
            "success": True,
            "destination": "api",
            "message": "Content available via GET /api/runs/{run_id}",
            "topic": topic,
            "content_keys": list(content.keys()),
            "published_at": datetime.now(timezone.utc).isoformat(),
            "quality_score": 0.9,
            "quality_reasoning": "API delivery requires no additional processing.",
        }

    # ── DESTINATION 2: WEBHOOK ────────────────────────────────────

    async def _publish_webhook(
        self,
        webhook_url: str,
        webhook_secret: str,
        payload: dict[str, Any],
        topic: str,
        run_id: str,
    ) -> dict[str, Any]:
        """POST final output to a webhook URL with HMAC-SHA256 signature.

        Retries 3x with exponential backoff (1s, 2s, 4s) on non-2xx responses.
        Includes HMAC-SHA256 signature for payload integrity verification.
        """
        timestamp = str(int(time.time()))
        webhook_payload = {
            "event": "pipeline.completed",
            "topic": topic,
            "run_id": run_id,
            "output": payload,
            "timestamp": timestamp,
        }

        payload_bytes = json.dumps(webhook_payload, default=str).encode("utf-8")

        # HMAC-SHA256 signature
        signature = hmac.new(
            webhook_secret.encode("utf-8"),
            payload_bytes,
            hashlib.sha256,
        ).hexdigest()

        headers = {
            "Content-Type": "application/json",
            "X-NEXUS-Signature": f"sha256={signature}",
            "X-NEXUS-Run-ID": run_id,
            "X-NEXUS-Timestamp": timestamp,
            "User-Agent": "NEXUS-Publisher/1.0",
        }

        # ── Retry loop: 3 attempts with exponential backoff ───
        last_error: str = ""
        last_status: int = 0

        for attempt in range(1, 4):
            try:
                async with httpx.AsyncClient(timeout=30) as client:
                    response = await client.post(
                        webhook_url,
                        content=payload_bytes,
                        headers=headers,
                    )
                    last_status = response.status_code

                    if response.status_code < 300:
                        return {
                            "success": True,
                            "destination": "webhook",
                            "webhook_url": webhook_url,
                            "status_code": response.status_code,
                            "delivered_at": datetime.now(timezone.utc).isoformat(),
                            "topic": topic,
                            "attempts": attempt,
                            "quality_score": 0.9,
                            "quality_reasoning": f"Webhook delivered on attempt {attempt}.",
                        }

                    last_error = f"HTTP {response.status_code}: {response.text[:300]}"
                    self._logger.warning(
                        "webhook_retry",
                        attempt=attempt,
                        status=response.status_code,
                        url=webhook_url,
                    )

            except httpx.RequestError as exc:
                last_error = str(exc)
                self._logger.warning(
                    "webhook_retry",
                    attempt=attempt,
                    error=last_error,
                    url=webhook_url,
                )

            # Exponential backoff: 1s, 2s, 4s
            if attempt < 3:
                await asyncio.sleep(2 ** (attempt - 1))

        # All retries exhausted
        return {
            "success": False,
            "destination": "webhook",
            "webhook_url": webhook_url,
            "status_code": last_status,
            "error": last_error,
            "delivered_at": None,
            "topic": topic,
            "attempts": 3,
            "quality_score": 0.1,
            "quality_reasoning": f"Webhook delivery failed after 3 attempts: {last_error}",
        }

    # ── DESTINATION 3: NOTION ─────────────────────────────────────

    async def _publish_notion(
        self,
        content: dict[str, Any],
        topic: str,
    ) -> dict[str, Any]:
        """Create a richly formatted Notion page with the article content.

        - Creates page in target database_id
        - Adds callout block at top: "Generated by NEXUS AI Pipeline"
        - Converts markdown → Notion blocks (headings, paragraphs, lists, bold)
        - Adds JSON-LD schema as code block at bottom
        - Returns: { notion_url, page_id, published_at }

        Requires NEXUS_NOTION_API_KEY and NEXUS_NOTION_DATABASE_ID env vars.
        """
        notion_key = getattr(settings, "notion_api_key", "")
        notion_db = getattr(settings, "notion_database_id", "")

        if not notion_key or not notion_db:
            self._logger.warning(
                "notion_not_configured",
                message="NEXUS_NOTION_API_KEY or NEXUS_NOTION_DATABASE_ID not set.",
            )
            return {
                "success": False,
                "destination": "notion",
                "error": "Notion API key or database ID not configured.",
                "topic": topic,
                "content_preview": str(content)[:200],
                "quality_score": 0.2,
                "quality_reasoning": "Notion integration not configured.",
            }

        try:
            title = content.get("optimized_title", content.get("title", topic))
            meta_desc = content.get("meta_description", "")
            article_content = content.get("optimized_content", content.get("content", ""))
            json_ld = content.get("json_ld_schema")

            # Build blocks: callout + article + code block
            blocks: list[dict[str, Any]] = []

            # ── Callout block at top ──────────────────────────
            blocks.append({
                "object": "block",
                "type": "callout",
                "callout": {
                    "rich_text": [
                        {
                            "type": "text",
                            "text": {"content": "Generated by NEXUS AI Pipeline"},
                            "annotations": {"bold": True},
                        }
                    ],
                    "icon": {"type": "emoji", "emoji": "🤖"},
                    "color": "blue_background",
                },
            })

            # ── Divider ──────────────────────────────────────
            blocks.append({"object": "block", "type": "divider", "divider": {}})

            # ── Article body (markdown → Notion blocks) ───────
            blocks.extend(self._markdown_to_notion_blocks(article_content))

            # ── JSON-LD schema as code block at bottom ────────
            if json_ld:
                blocks.append({"object": "block", "type": "divider", "divider": {}})
                json_str = json.dumps(json_ld, indent=2) if isinstance(json_ld, dict) else str(json_ld)
                blocks.append({
                    "object": "block",
                    "type": "code",
                    "code": {
                        "rich_text": [{"type": "text", "text": {"content": json_str[:2000]}}],
                        "language": "json",
                        "caption": [{"type": "text", "text": {"content": "JSON-LD Schema Markup"}}],
                    },
                })

            # ── Create page via Notion API ────────────────────
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.post(
                    "https://api.notion.com/v1/pages",
                    headers={
                        "Authorization": f"Bearer {notion_key}",
                        "Notion-Version": "2022-06-28",
                        "Content-Type": "application/json",
                    },
                    json={
                        "parent": {"database_id": notion_db},
                        "properties": {
                            "title": {
                                "title": [{"text": {"content": title}}]
                            },
                            "Description": {
                                "rich_text": [{"text": {"content": meta_desc[:200]}}]
                            },
                        },
                        "children": blocks[:100],  # Notion API limit
                    },
                )

            if response.status_code == 200:
                page_data = response.json()
                notion_url = page_data.get("url", "")
                page_id = page_data.get("id", "")

                return {
                    "success": True,
                    "destination": "notion",
                    "page_id": page_id,
                    "notion_url": notion_url,
                    "published_at": datetime.now(timezone.utc).isoformat(),
                    "topic": topic,
                    "title": title,
                    "blocks_count": len(blocks),
                    "quality_score": 0.9,
                    "quality_reasoning": "Successfully published to Notion.",
                }
            else:
                return {
                    "success": False,
                    "destination": "notion",
                    "error": response.text[:500],
                    "status_code": response.status_code,
                    "topic": topic,
                    "quality_score": 0.2,
                    "quality_reasoning": f"Notion API returned status {response.status_code}.",
                }

        except Exception as exc:
            self._logger.error("notion_publish_failed", error=str(exc))
            return {
                "success": False,
                "destination": "notion",
                "error": str(exc),
                "topic": topic,
                "quality_score": 0.1,
                "quality_reasoning": f"Notion publishing failed: {exc}",
            }

    # ── Markdown → Notion Block Converter ─────────────────────────

    @staticmethod
    def _markdown_to_notion_blocks(markdown: str) -> list[dict[str, Any]]:
        """Convert markdown content to Notion block format.

        Handles:
        - # / ## / ### headings (heading_1, heading_2, heading_3)
        - **bold** annotations
        - Bullet lists (- or *)
        - Numbered lists (1. 2. etc.)
        - Paragraphs with 2000-char Notion limit
        """
        blocks: list[dict[str, Any]] = []
        lines = markdown.split("\n")

        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue

            if stripped.startswith("### "):
                blocks.append({
                    "object": "block",
                    "type": "heading_3",
                    "heading_3": {
                        "rich_text": PublisherAgent._parse_inline_markdown(stripped[4:])
                    },
                })
            elif stripped.startswith("## "):
                blocks.append({
                    "object": "block",
                    "type": "heading_2",
                    "heading_2": {
                        "rich_text": PublisherAgent._parse_inline_markdown(stripped[3:])
                    },
                })
            elif stripped.startswith("# "):
                blocks.append({
                    "object": "block",
                    "type": "heading_1",
                    "heading_1": {
                        "rich_text": PublisherAgent._parse_inline_markdown(stripped[2:])
                    },
                })
            elif stripped.startswith("- ") or stripped.startswith("* "):
                blocks.append({
                    "object": "block",
                    "type": "bulleted_list_item",
                    "bulleted_list_item": {
                        "rich_text": PublisherAgent._parse_inline_markdown(stripped[2:])
                    },
                })
            elif stripped.startswith(tuple(f"{i}. " for i in range(1, 30))):
                text = stripped.split(". ", 1)[-1]
                blocks.append({
                    "object": "block",
                    "type": "numbered_list_item",
                    "numbered_list_item": {
                        "rich_text": PublisherAgent._parse_inline_markdown(text)
                    },
                })
            else:
                # Paragraph — Notion has a 2000 char limit per rich_text block
                content = stripped[:2000]
                blocks.append({
                    "object": "block",
                    "type": "paragraph",
                    "paragraph": {
                        "rich_text": PublisherAgent._parse_inline_markdown(content)
                    },
                })

        return blocks

    @staticmethod
    def _parse_inline_markdown(text: str) -> list[dict[str, Any]]:
        """Parse inline markdown (bold) into Notion rich_text segments.

        Converts **bold text** into annotated Notion rich_text objects.
        """
        segments: list[dict[str, Any]] = []
        # Split on **bold** markers
        parts = re.split(r"\*\*(.*?)\*\*", text)

        for i, part in enumerate(parts):
            if not part:
                continue
            if i % 2 == 1:
                # Bold segment
                segments.append({
                    "type": "text",
                    "text": {"content": part[:2000]},
                    "annotations": {"bold": True},
                })
            else:
                # Normal segment
                segments.append({
                    "type": "text",
                    "text": {"content": part[:2000]},
                })

        if not segments:
            segments.append({"type": "text", "text": {"content": text[:2000]}})

        return segments

    # ── Registry ──────────────────────────────────────────────────

    def get_capability(self) -> dict[str, Any]:
        """Return capability info for the agent registry."""
        base = super().get_capability()
        base["input_schema"] = {
            "type": "object",
            "properties": {
                "topic": {"type": "string", "description": "Content topic"},
                "platform": {
                    "type": "string",
                    "enum": ["api", "notion", "webhook"],
                    "default": "api",
                    "description": "Delivery destination",
                },
                "webhook_url": {
                    "type": "string",
                    "description": "Webhook URL (required if platform='webhook')",
                },
                "webhook_secret": {
                    "type": "string",
                    "description": "HMAC secret for webhook signature (optional)",
                },
            },
            "required": ["topic"],
        }
        base["output_schema"] = {
            "type": "object",
            "properties": {
                "success": {"type": "boolean"},
                "destination": {"type": "string"},
                "quality_score": {"type": "number"},
                "published_at": {"type": "string"},
            },
        }
        return base
