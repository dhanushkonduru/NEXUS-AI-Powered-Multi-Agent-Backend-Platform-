"use client";

import { cn, formatDuration, qualityColor } from "@/lib/utils";
import { AGENT_COLORS, AGENT_DISPLAY_NAMES, type AgentStateMap } from "@/lib/types";

interface PipelineProgressProps {
    agents: string[];
    agentStates: AgentStateMap;
    className?: string;
}

/** Animated SVG check that draws in with stroke animation */
function AnimatedCheck({ color, size = 16 }: { color: string; size?: number }) {
    return (
        <svg
            width={size}
            height={size}
            viewBox="0 0 24 24"
            fill="none"
            stroke={color}
            strokeWidth="3"
            strokeLinecap="round"
            strokeLinejoin="round"
        >
            <path
                d="M20 6L9 17l-5-5"
                style={{
                    strokeDasharray: 30,
                    strokeDashoffset: 0,
                    animation: "draw-check 0.4s ease-out forwards",
                }}
            />
        </svg>
    );
}

/** Rotating ring around the active step dot */
function RotatingRing({ color }: { color: string }) {
    return (
        <svg
            width="44"
            height="44"
            viewBox="0 0 44 44"
            className="absolute -inset-0.5"
            style={{ animation: "ring-rotate 2s linear infinite" }}
        >
            <circle
                cx="22"
                cy="22"
                r="20"
                fill="none"
                stroke={color}
                strokeWidth="2"
                strokeDasharray="16 8"
                strokeLinecap="round"
                opacity="0.5"
            />
        </svg>
    );
}

export function PipelineProgress({ agents, agentStates, className }: PipelineProgressProps) {
    return (
        <div className={cn("nx-card p-5", className)}>
            <div className="flex items-center gap-2 overflow-x-auto">
                {agents.map((agent, i) => {
                    const state = agentStates[agent];
                    const colors = AGENT_COLORS[agent] || AGENT_COLORS.orchestrator;
                    const displayName = AGENT_DISPLAY_NAMES[agent] || agent;
                    const status = state?.status ?? "pending";
                    const isRunning = status === "running";
                    const isCompleted = status === "completed";
                    const isFailed = status === "failed";
                    const isPending = status === "pending";
                    const nextAgent = agents[i + 1];
                    const nextColors = AGENT_COLORS[nextAgent] || colors;

                    return (
                        <div key={agent} className="flex items-center gap-0">
                            {/* Step Node */}
                            <div className="flex flex-col items-center gap-1.5 px-3">
                                {/* Circle with optional rotating ring */}
                                <div className="relative">
                                    {isRunning && <RotatingRing color={colors.color} />}
                                    <div
                                        className={cn(
                                            "flex h-10 w-10 items-center justify-center rounded-full border-2 transition-all duration-500",
                                            isPending && "border-dashed border-[var(--border-color)]",
                                            isRunning && "animate-pulse-glow",
                                            isCompleted && "border-solid",
                                            isFailed && "border-solid border-[#EF4444]"
                                        )}
                                        style={{
                                            borderColor: isPending ? undefined : isFailed ? "#EF4444" : colors.color,
                                            background: isCompleted || isRunning ? `${colors.color}20` : "transparent",
                                            boxShadow: isCompleted ? `0 0 12px ${colors.color}30` : undefined,
                                        }}
                                    >
                                        {isCompleted ? (
                                            <AnimatedCheck color={colors.color} />
                                        ) : isFailed ? (
                                            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#EF4444" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                                                <path d="M18 6L6 18M6 6l12 12" />
                                            </svg>
                                        ) : isRunning ? (
                                            <div className="h-3 w-3 animate-spin-slow rounded-sm" style={{ background: colors.color }} />
                                        ) : (
                                            <div className="h-2 w-2 rounded-full bg-[var(--text-dim)]" />
                                        )}
                                    </div>
                                </div>

                                {/* Label */}
                                <span
                                    className="text-[10px] font-bold uppercase tracking-[0.12em] whitespace-nowrap"
                                    style={{ color: isPending ? "var(--text-dim)" : colors.color }}
                                >
                                    {displayName.replace(" Agent", "")}
                                </span>

                                {/* Duration + Quality */}
                                <div className="flex items-center gap-1.5 h-4">
                                    {state?.duration_ms != null && state.duration_ms > 0 && (
                                        <span className="mono-data text-[10px] text-[var(--text-muted)]">
                                            {formatDuration(state.duration_ms)}
                                        </span>
                                    )}
                                    {state?.quality_score != null && (
                                        <span
                                            className="mono-data text-[10px] font-medium"
                                            style={{ color: qualityColor(state.quality_score) }}
                                        >
                                            {state.quality_score.toFixed(2)}
                                        </span>
                                    )}
                                    {isRunning && (
                                        <span className="text-[10px] text-[var(--text-dim)] italic">running...</span>
                                    )}
                                </div>
                            </div>

                            {/* Connector Line — animated dashes when pipeline is running */}
                            {i < agents.length - 1 && (
                                <div className="flex items-center self-start mt-5">
                                    {isCompleted ? (
                                        /* Completed: solid gradient line */
                                        <div
                                            className="h-0.5 w-14 rounded-full"
                                            style={{
                                                background: `linear-gradient(90deg, ${colors.color}, ${nextColors.color})`,
                                                boxShadow: `0 0 4px ${colors.color}30`,
                                            }}
                                        />
                                    ) : isRunning ? (
                                        /* Running: animated flowing dashes */
                                        <svg width="56" height="4" className="overflow-visible">
                                            <line
                                                x1="0"
                                                y1="2"
                                                x2="56"
                                                y2="2"
                                                stroke={colors.color}
                                                strokeWidth="2"
                                                strokeDasharray="6 4"
                                                strokeLinecap="round"
                                                opacity="0.6"
                                                style={{ animation: "dash-flow 1s linear infinite" }}
                                            />
                                        </svg>
                                    ) : (
                                        /* Pending: dashed gray line */
                                        <svg width="56" height="4">
                                            <line
                                                x1="0"
                                                y1="2"
                                                x2="56"
                                                y2="2"
                                                stroke="var(--border-color)"
                                                strokeWidth="1.5"
                                                strokeDasharray="4 4"
                                                strokeLinecap="round"
                                            />
                                        </svg>
                                    )}
                                    <svg
                                        width="8"
                                        height="8"
                                        viewBox="0 0 8 8"
                                        fill={isCompleted ? nextColors.color : "var(--text-dim)"}
                                        className="flex-shrink-0"
                                        style={{ opacity: isPending ? 0.4 : 1 }}
                                    >
                                        <path d="M0 0L8 4L0 8z" />
                                    </svg>
                                </div>
                            )}
                        </div>
                    );
                })}
            </div>
        </div>
    );
}
