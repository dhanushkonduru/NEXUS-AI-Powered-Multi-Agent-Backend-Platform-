"use client";

import { useEffect, useRef } from "react";
import { AGENT_COLORS, AGENT_DISPLAY_NAMES, type RunEvent } from "@/lib/types";
import { LiveIndicator } from "@/components/shared/LiveIndicator";

interface LiveEventFeedProps {
    events: RunEvent[];
    className?: string;
}

export function LiveEventFeed({ events, className }: LiveEventFeedProps) {
    const endRef = useRef<HTMLDivElement>(null);

    useEffect(() => {
        endRef.current?.scrollIntoView({ behavior: "smooth" });
    }, [events.length]);

    return (
        <div className={`rounded-xl border border-[var(--border-color)] bg-[var(--bg-surface)] flex flex-col ${className || ""}`}>
            <div className="flex items-center gap-2 border-b border-[var(--border-color)] px-4 py-3">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-primary)]">
                    Event Stream
                </h4>
                <LiveIndicator color="#3B82F6" size="sm" />
            </div>

            <div className="flex-1 overflow-y-auto p-3" style={{ maxHeight: 420 }}>
                {events.length === 0 ? (
                    <div className="flex h-32 items-center justify-center text-center">
                        <p className="text-xs italic text-[var(--text-dim)]">
                            Waiting for events…
                        </p>
                    </div>
                ) : (
                    <div className="space-y-1">
                        {events.map((event, i) => {
                            const colors = AGENT_COLORS[event.agent] || AGENT_COLORS.orchestrator;
                            const displayName = AGENT_DISPLAY_NAMES[event.agent] || event.agent;
                            const eventType = event.event?.toUpperCase?.() ?? "";
                            const time = event.timestamp
                                ? new Date(event.timestamp).toLocaleTimeString("en-US", {
                                    hour12: false,
                                    hour: "2-digit",
                                    minute: "2-digit",
                                    second: "2-digit",
                                })
                                : "";

                            const eventColor =
                                eventType === "ERROR"
                                    ? "#EF4444"
                                    : eventType === "COMPLETE"
                                        ? "#10B981"
                                        : eventType === "RETRY"
                                            ? "#F59E0B"
                                            : "#3B82F6";

                            return (
                                <div
                                    key={i}
                                    className="flex items-start gap-2 rounded px-2 py-1 animate-slide-in-left hover:bg-[var(--bg-elevated)]"
                                    style={{ animationDelay: `${Math.min(i * 20, 200)}ms` }}
                                >
                                    <span className="mono-data flex-shrink-0 text-[10px] text-[var(--text-dim)] mt-0.5">
                                        {time}
                                    </span>
                                    <span
                                        className="flex-shrink-0 text-[10px] font-bold uppercase"
                                        style={{ color: colors.color }}
                                    >
                                        {displayName.replace(" Agent", "").slice(0, 8)}
                                    </span>
                                    <span
                                        className="mono-data flex-shrink-0 rounded px-1 py-0.5 text-[9px] font-bold"
                                        style={{
                                            background: `${eventColor}20`,
                                            color: eventColor,
                                        }}
                                    >
                                        {eventType}
                                    </span>
                                    {typeof event.data?.message === "string" && (
                                        <span className="text-[11px] text-[var(--text-muted)] truncate">
                                            {event.data.message}
                                        </span>
                                    )}
                                </div>
                            );
                        })}
                        <div ref={endRef} />
                    </div>
                )}
            </div>
        </div>
    );
}
