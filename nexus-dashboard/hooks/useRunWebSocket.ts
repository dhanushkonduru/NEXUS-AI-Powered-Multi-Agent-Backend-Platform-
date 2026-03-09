"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { AgentState, AgentStateMap, LogEntry, RunEvent, RunStatus } from "@/lib/types";

interface UseRunWebSocketReturn {
    events: RunEvent[];
    agentStates: AgentStateMap;
    runStatus: RunStatus;
    isConnected: boolean;
    reconnectAttempts: number;
}

export function useRunWebSocket(runId: string | null): UseRunWebSocketReturn {
    const [events, setEvents] = useState<RunEvent[]>([]);
    const [agentStates, setAgentStates] = useState<AgentStateMap>({});
    const [runStatus, setRunStatus] = useState<RunStatus>("PENDING");
    const [isConnected, setIsConnected] = useState(false);
    const [reconnectAttempts, setReconnectAttempts] = useState(0);
    const wsRef = useRef<WebSocket | null>(null);
    const reconnectTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
    const isMounted = useRef(true);

    const processEvent = useCallback((event: RunEvent) => {
        setEvents((prev) => [...prev.slice(-199), event]);

        const agentName = event.agent;
        const eventType = event.event?.toUpperCase?.() ?? "";

        if (agentName === "orchestrator") {
            if (eventType === "COMPLETE") setRunStatus("COMPLETED");
            else if (eventType === "ERROR") setRunStatus("FAILED");
            else if (eventType === "START") setRunStatus("RUNNING");
            return;
        }

        setAgentStates((prev) => {
            const existing: AgentState = prev[agentName] || {
                status: "pending",
                logs: [],
                retryCount: 0,
            };

            const newLog: LogEntry = {
                timestamp: event.timestamp || new Date().toISOString(),
                message:
                    (event.data?.message as string) ||
                    (event.data?.step as string) ||
                    eventType,
                level:
                    eventType === "ERROR"
                        ? "error"
                        : eventType === "COMPLETE"
                            ? "success"
                            : eventType === "RETRY"
                                ? "warning"
                                : "info",
            };

            let updated: AgentState;

            switch (eventType) {
                case "START":
                    updated = {
                        ...existing,
                        status: "running",
                        startedAt: event.timestamp,
                        logs: [...existing.logs, newLog],
                    };
                    break;
                case "PROGRESS":
                    updated = {
                        ...existing,
                        status: "running",
                        logs: [...existing.logs.slice(-98), newLog],
                    };
                    break;
                case "COMPLETE":
                    updated = {
                        ...existing,
                        status: "completed",
                        completedAt: event.timestamp,
                        quality_score: (event.data?.quality_score as number) ?? existing.quality_score,
                        tokens_used: (event.data?.tokens_used as number) ?? existing.tokens_used,
                        output: (event.data as Record<string, unknown>) ?? existing.output,
                        logs: [...existing.logs, newLog],
                    };
                    break;
                case "ERROR":
                    updated = {
                        ...existing,
                        status: "failed",
                        error: (event.data?.error as string) ?? "Unknown error",
                        logs: [...existing.logs, newLog],
                    };
                    break;
                case "RETRY":
                    updated = {
                        ...existing,
                        status: "retrying",
                        retryCount: (existing.retryCount ?? 0) + 1,
                        logs: [...existing.logs, newLog],
                    };
                    break;
                default:
                    updated = {
                        ...existing,
                        logs: [...existing.logs.slice(-98), newLog],
                    };
            }

            return { ...prev, [agentName]: updated };
        });
    }, []);

    useEffect(() => {
        isMounted.current = true;

        if (!runId) return;

        const wsUrl = `${process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000"}/ws/runs/${runId}`;

        function connect() {
            if (!isMounted.current) return;

            const ws = new WebSocket(wsUrl);
            wsRef.current = ws;

            ws.onopen = () => {
                if (!isMounted.current) return;
                setIsConnected(true);
                setReconnectAttempts(0);
            };

            ws.onmessage = (msg) => {
                if (!isMounted.current) return;
                try {
                    const data = JSON.parse(msg.data);

                    // Handle system events
                    if (data.event === "connected") return;
                    if (data.event === "pong") return;
                    if (data.event === "ping") {
                        ws.send(JSON.stringify({ action: "ping" }));
                        return;
                    }
                    if (data.event === "stream_end") return;

                    // Handle buffered events batch
                    if (data.event === "buffered_events") return;

                    // Process agent event
                    processEvent(data as RunEvent);
                } catch {
                    // ignore parse errors
                }
            };

            ws.onclose = () => {
                if (!isMounted.current) return;
                setIsConnected(false);

                // Auto-reconnect with exponential backoff
                setReconnectAttempts((prev) => {
                    const next = prev + 1;
                    if (next > 10) return next; // give up after 10 attempts
                    const delay = Math.min(1000 * Math.pow(2, prev), 30000);
                    reconnectTimer.current = setTimeout(connect, delay);
                    return next;
                });
            };

            ws.onerror = () => {
                ws.close();
            };
        }

        connect();

        return () => {
            isMounted.current = false;
            if (reconnectTimer.current) clearTimeout(reconnectTimer.current);
            if (wsRef.current) {
                wsRef.current.close();
                wsRef.current = null;
            }
        };
    }, [runId, processEvent]);

    return { events, agentStates, runStatus, isConnected, reconnectAttempts };
}
