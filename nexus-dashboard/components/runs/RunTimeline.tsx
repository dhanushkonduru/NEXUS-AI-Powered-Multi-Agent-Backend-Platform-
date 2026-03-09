"use client";

import { AGENT_COLORS, AGENT_DISPLAY_NAMES, type AgentStateMap } from "@/lib/types";
import { formatDuration } from "@/lib/utils";
import { cn } from "@/lib/utils";

interface RunTimelineProps {
    agents: string[];
    agentStates: AgentStateMap;
    className?: string;
}

export function RunTimeline({ agents, agentStates, className }: RunTimelineProps) {
    // Calculate timeline bounds
    let minTime = Infinity;
    let maxTime = 0;

    const bars: {
        agent: string;
        start: number;
        end: number;
        duration: number;
        color: string;
    }[] = [];

    agents.forEach((agent) => {
        const state = agentStates[agent];
        if (!state?.startedAt) return;

        const start = new Date(state.startedAt).getTime();
        const end = state.completedAt
            ? new Date(state.completedAt).getTime()
            : state.duration_ms
                ? start + state.duration_ms
                : Date.now();

        if (start < minTime) minTime = start;
        if (end > maxTime) maxTime = end;

        bars.push({
            agent,
            start,
            end,
            duration: end - start,
            color: AGENT_COLORS[agent]?.color || "#3B82F6",
        });
    });

    const totalDuration = maxTime - minTime || 1;

    if (bars.length === 0) return null;

    return (
        <div className={cn("rounded-xl border border-[var(--border-color)] bg-[var(--bg-surface)] p-5", className)}>
            <div className="mb-4 flex items-center justify-between">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-primary)]">
                    Execution Timeline
                </h4>
                <span className="mono-data text-xs text-[var(--text-muted)]">
                    Total: {formatDuration(totalDuration)}
                </span>
            </div>

            <div className="space-y-2">
                {bars.map((bar) => {
                    const leftPct = ((bar.start - minTime) / totalDuration) * 100;
                    const widthPct = Math.max((bar.duration / totalDuration) * 100, 2);
                    const displayName = AGENT_DISPLAY_NAMES[bar.agent]?.replace(" Agent", "") || bar.agent;

                    return (
                        <div key={bar.agent} className="flex items-center gap-3">
                            <span className="w-16 flex-shrink-0 text-[10px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                                {displayName}
                            </span>
                            <div className="relative flex-1 h-7 rounded bg-[var(--bg-elevated)]">
                                <div
                                    className="absolute inset-y-0 flex items-center justify-end rounded px-2 transition-all duration-700 ease-out"
                                    style={{
                                        left: `${leftPct}%`,
                                        width: `${widthPct}%`,
                                        background: `linear-gradient(90deg, ${bar.color}80, ${bar.color})`,
                                    }}
                                >
                                    <span className="mono-data text-[10px] font-medium text-white whitespace-nowrap">
                                        {formatDuration(bar.duration)}
                                    </span>
                                </div>
                            </div>
                        </div>
                    );
                })}
            </div>

            {/* Time axis labels */}
            <div className="mt-2 flex items-center justify-between pl-19">
                <span className="mono-data text-[9px] text-[var(--text-dim)]">0s</span>
                <span className="mono-data text-[9px] text-[var(--text-dim)]">
                    {formatDuration(totalDuration / 2)}
                </span>
                <span className="mono-data text-[9px] text-[var(--text-dim)]">
                    {formatDuration(totalDuration)}
                </span>
            </div>
        </div>
    );
}
