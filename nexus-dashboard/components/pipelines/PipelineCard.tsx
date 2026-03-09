"use client";

import { AGENT_COLORS, AGENT_DISPLAY_NAMES, type Pipeline } from "@/lib/types";
import Link from "next/link";

interface PipelineCardProps {
    pipeline: Pipeline;
}

export function PipelineCard({ pipeline }: PipelineCardProps) {
    const agents = pipeline.config_json?.agents || [];
    const threshold = pipeline.config_json?.quality_threshold || 0.6;
    const primaryColor = agents.length > 0
        ? (AGENT_COLORS[agents[0]]?.color || "#3B82F6")
        : "#3B82F6";

    return (
        <Link
            href={`/pipelines/${pipeline.id}`}
            className="nx-card nx-card-accent group block p-5"
            style={{ "--accent-color": primaryColor } as React.CSSProperties}
        >
            <div className="flex items-start justify-between">
                <div>
                    <h3 className="text-sm font-bold text-[var(--text-primary)] group-hover:text-[#3B82F6] transition-colors">
                        {pipeline.name}
                    </h3>
                    {pipeline.description && (
                        <p className="mt-1 description-text line-clamp-2 text-xs">
                            {pipeline.description}
                        </p>
                    )}
                </div>
                <span className="mono-data text-[10px] text-[var(--text-dim)] bg-[var(--bg-elevated)] px-1.5 py-0.5 rounded">
                    v{pipeline.version}
                </span>
            </div>

            {/* Agent sequence */}
            <div className="mt-4 flex items-center gap-1.5">
                {agents.map((agent: string, i: number) => {
                    const colors = AGENT_COLORS[agent] || AGENT_COLORS.orchestrator;
                    const label = AGENT_DISPLAY_NAMES[agent]?.replace(" Agent", "") || agent;
                    return (
                        <div key={agent} className="flex items-center gap-1.5">
                            <span
                                className="capability-badge"
                                style={{ "--badge-color": colors.color } as React.CSSProperties}
                            >
                                {label}
                            </span>
                            {i < agents.length - 1 && (
                                <svg width="10" height="10" viewBox="0 0 10 10" fill="var(--text-dim)">
                                    <path d="M2 1L8 5L2 9z" />
                                </svg>
                            )}
                        </div>
                    );
                })}
            </div>

            {/* Config stats */}
            <div className="mt-3 flex items-center gap-1">
                <div className="stat-divider !h-3" />
                <span className="mono-data text-[10px] text-[var(--text-dim)] px-2">
                    Quality: {(threshold * 100).toFixed(0)}%
                </span>
                <div className="stat-divider !h-3" />
                <span className="mono-data text-[10px] text-[var(--text-dim)] px-2">
                    Retries: {pipeline.config_json?.max_retries ?? 2}
                </span>
                <div className="stat-divider !h-3" />
                <span className="mono-data text-[10px] text-[var(--text-dim)] px-2 capitalize">
                    {pipeline.config_json?.execution_mode || "sequential"}
                </span>
            </div>
        </Link>
    );
}
