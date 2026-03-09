"""
WebSocket & SSE Router — Real-time event streaming for pipeline runs.

Phase 2: Enhanced with event buffering for late-connecting clients,
ping/pong keepalive, and proper stream lifecycle management.

Endpoints:
  GET /api/runs/{run_id}/stream — SSE stream of agent events
  WS  /ws/runs/{run_id}        — WebSocket for live dashboard updates
"""

from __future__ import annotations

import asyncio
import json
from uuid import UUID

import structlog
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from starlette.responses import StreamingResponse

from core.redis_client import subscribe_to_run
from orchestrator.memory import RedisAgentMemory

logger = structlog.get_logger(__name__)

router = APIRouter(tags=["realtime"])


# ── SSE (Server-Sent Events) ────────────────────────────────────


@router.get(
    "/api/runs/{run_id}/stream",
    summary="SSE stream of real-time agent events",
    response_class=StreamingResponse,
)
async def stream_run_events(run_id: UUID):
    """Stream real-time agent events for a pipeline run via SSE.

    Features:
    - Sends buffered events first (catch-up for late connections)
    - Streams live events as they happen
    - Sends heartbeat every 15 seconds
    - Auto-closes when pipeline completes or errors

    Client usage:
        const events = new EventSource('/api/runs/{run_id}/stream');
        events.onmessage = (e) => console.log(JSON.parse(e.data));
    """

    async def event_generator():
        # ── Send buffered events (catch-up) ──────────────────
        try:
            buffered = await RedisAgentMemory.get_buffered_events(run_id)
            if buffered:
                for event in buffered:
                    yield f"data: {json.dumps(event)}\n\n"
        except Exception:
            pass  # Buffer read failure shouldn't block the stream

        # ── Subscribe to live events ─────────────────────────
        pubsub = await subscribe_to_run(run_id)
        try:
            # Send connection confirmation
            yield f"data: {json.dumps({'event': 'connected', 'run_id': str(run_id)})}\n\n"

            heartbeat_interval = 15  # seconds
            last_heartbeat = asyncio.get_event_loop().time()

            while True:
                # Check for new messages with timeout
                try:
                    message = await asyncio.wait_for(
                        pubsub.get_message(
                            ignore_subscribe_messages=True,
                            timeout=1.0,
                        ),
                        timeout=2.0,
                    )
                except asyncio.TimeoutError:
                    message = None

                if message and message["type"] == "message":
                    data = message["data"]
                    yield f"data: {data}\n\n"

                    # Check if pipeline completed or errored
                    try:
                        parsed = json.loads(data)
                        event_type = parsed.get("event", "")
                        agent = parsed.get("agent", "")
                        if agent == "orchestrator" and event_type in ("COMPLETE", "ERROR"):
                            yield f"data: {json.dumps({'event': 'stream_end'})}\n\n"
                            break
                    except json.JSONDecodeError:
                        pass

                # Send heartbeat
                now = asyncio.get_event_loop().time()
                if now - last_heartbeat >= heartbeat_interval:
                    yield f": heartbeat\n\n"
                    last_heartbeat = now

        except asyncio.CancelledError:
            pass
        except Exception as exc:
            logger.error("sse_stream_error", run_id=str(run_id), error=str(exc))
            yield f"data: {json.dumps({'event': 'error', 'error': str(exc)})}\n\n"
        finally:
            try:
                await pubsub.unsubscribe()
                await pubsub.aclose()
            except Exception:
                pass

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ── WebSocket ────────────────────────────────────────────────────


@router.websocket("/ws/runs/{run_id}")
async def websocket_run(websocket: WebSocket, run_id: UUID):
    """WebSocket endpoint for live dashboard updates.

    Features:
    - Sends buffered events on connect (catch-up)
    - Streams all agent events in real time
    - Ping every 30 seconds to keep alive
    - Bidirectional: supports client messages for HITL features
    - Proper cleanup on disconnect

    Client usage:
        const ws = new WebSocket('ws://localhost:8000/ws/runs/{run_id}');
        ws.onmessage = (e) => console.log(JSON.parse(e.data));
    """
    await websocket.accept()
    logger.info("websocket_connected", run_id=str(run_id))

    pubsub = await subscribe_to_run(run_id)

    try:
        # ── Send connection confirmation ─────────────────────
        await websocket.send_json({
            "event": "connected",
            "run_id": str(run_id),
        })

        # ── Send buffered events (catch-up) ──────────────────
        try:
            buffered = await RedisAgentMemory.get_buffered_events(run_id)
            if buffered:
                await websocket.send_json({
                    "event": "buffered_events",
                    "count": len(buffered),
                })
                for event in buffered:
                    await websocket.send_json(event)
        except Exception:
            pass  # Buffer read failure shouldn't close the connection

        # ── Create concurrent tasks ──────────────────────────

        async def forward_events():
            """Forward Redis Pub/Sub events → WebSocket."""
            while True:
                try:
                    message = await asyncio.wait_for(
                        pubsub.get_message(
                            ignore_subscribe_messages=True,
                            timeout=1.0,
                        ),
                        timeout=2.0,
                    )
                except asyncio.TimeoutError:
                    message = None

                if message and message["type"] == "message":
                    try:
                        data = json.loads(message["data"])
                        await websocket.send_json(data)

                        # Check for pipeline completion
                        if (
                            data.get("agent") == "orchestrator"
                            and data.get("event") in ("COMPLETE", "ERROR")
                        ):
                            await websocket.send_json({"event": "stream_end"})
                            return  # Exit the forward loop
                    except (json.JSONDecodeError, Exception):
                        pass

        async def receive_messages():
            """Receive client messages (for HITL features)."""
            while True:
                try:
                    data = await websocket.receive_json()
                    # Handle client messages
                    action = data.get("action", "")

                    if action == "cancel":
                        await websocket.send_json({
                            "event": "acknowledged",
                            "action": "cancel",
                        })
                    elif action == "ping":
                        await websocket.send_json({
                            "event": "pong",
                        })
                    elif action == "approve":
                        # Future: human-in-the-loop approval
                        await websocket.send_json({
                            "event": "acknowledged",
                            "action": "approve",
                            "message": "HITL approval coming in Phase 4",
                        })
                except WebSocketDisconnect:
                    break
                except Exception:
                    break

        async def keepalive():
            """Send ping every 30 seconds to keep connection alive."""
            while True:
                await asyncio.sleep(30)
                try:
                    await websocket.send_json({"event": "ping"})
                except Exception:
                    break

        # Run all tasks concurrently
        forward_task = asyncio.create_task(forward_events())
        receive_task = asyncio.create_task(receive_messages())
        keepalive_task = asyncio.create_task(keepalive())

        done, pending = await asyncio.wait(
            [forward_task, receive_task, keepalive_task],
            return_when=asyncio.FIRST_COMPLETED,
        )

        for task in pending:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

    except WebSocketDisconnect:
        logger.info("websocket_disconnected", run_id=str(run_id))
    except Exception as exc:
        logger.error("websocket_error", run_id=str(run_id), error=str(exc))
    finally:
        try:
            await pubsub.unsubscribe()
            await pubsub.aclose()
        except Exception:
            pass
        logger.info("websocket_cleanup_complete", run_id=str(run_id))
