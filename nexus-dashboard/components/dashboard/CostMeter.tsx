"use client";

import { useState } from "react";
import { AGENT_COLORS } from "@/lib/types";

interface CostMeterProps {
    todayUsd: number;
    monthUsd: number;
    dailyBudget: number;
    byAgent?: Record<string, { cost_usd: number }>;
}

export function CostMeter({
    todayUsd = 0,
    monthUsd = 0,
    dailyBudget = 10,
    byAgent = {},
}: CostMeterProps) {
    const [expanded, setExpanded] = useState(false);
    const pct = Math.min((todayUsd / dailyBudget) * 100, 100);

    const agentEntries = Object.entries(byAgent).sort(
        (a, b) => b[1].cost_usd - a[1].cost_usd
    );

    const barColor =
        pct > 90 ? "#EF4444" : pct > 70 ? "#F59E0B" : "#10B981";

    return (
        <div
            className="nx-card cursor-pointer"
            onClick={() => setExpanded(!expanded)}
            role="button"
            aria-label="Cost meter - click to expand"
            tabIndex={0}
            onKeyDown={(e) => e.key === "Enter" && setExpanded(!expanded)}
        >
            <div className="p-4">
                {/* Header */}
                <div className="flex items-center justify-between mb-3">
                    <span className="section-header">Cost Tracker</span>
                    <svg
                        width="14"
                        height="14"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="2"
                        className={`text-[var(--text-dim)] transition-transform duration-200 ${expanded ? "rotate-180" : ""}`}
                    >
                        <path d="M6 9l6 6 6-6" />
                    </svg>
                </div>

                {/* Today row */}
                <div className="flex items-center justify-between mb-2">
                    <span className="text-xs text-[var(--text-muted)]">TODAY</span>
                    <span className="data-value text-lg font-bold text-[var(--text-primary)]">
                        ${todayUsd.toFixed(2)}
                    </span>
                </div>

                {/* Progress bar */}
                <div className="h-2 rounded-full bg-[var(--bg-elevated)] overflow-hidden mb-2">
                    <div
                        className="h-full rounded-full transition-all duration-500"
                        style={{
                            width: `${pct}%`,
                            background: `linear-gradient(90deg, ${barColor}80, ${barColor})`,
                            boxShadow: `0 0 8px ${barColor}40`,
                        }}
                    />
                </div>
                <div className="flex items-center justify-between text-[10px] text-[var(--text-dim)]">
                    <span>{pct.toFixed(0)}% of daily budget</span>
                    <span>${dailyBudget.toFixed(0)} limit</span>
                </div>

                {/* MTD */}
                <div className="flex items-center justify-between mt-3 pt-3 border-t border-[var(--border-subtle)]">
                    <span className="text-xs text-[var(--text-muted)]">MTD</span>
                    <span className="data-value text-sm font-semibold text-[var(--text-primary)]">
                        ${monthUsd.toFixed(2)}
                    </span>
                </div>

                {/* Expanded: agent breakdown */}
                {expanded && agentEntries.length > 0 && (
                    <div className="mt-3 pt-3 border-t border-[var(--border-subtle)] space-y-2 animate-slide-in-up">
                        <span className="section-header">By Agent</span>
                        {agentEntries.map(([name, data]) => {
                            const agentColor = AGENT_COLORS[name]?.color || "#64748B";
                            return (
                                <div key={name} className="flex items-center justify-between">
                                    <div className="flex items-center gap-2">
                                        <span
                                            className="h-2 w-2 rounded-full"
                                            style={{ background: agentColor }}
                                        />
                                        <span className="text-xs text-[var(--text-muted)] capitalize">
                                            {name}
                                        </span>
                                    </div>
                                    <span className="data-value text-xs text-[var(--text-primary)]">
                                        ${data.cost_usd.toFixed(4)}
                                    </span>
                                </div>
                            );
                        })}
                    </div>
                )}
            </div>
        </div>
    );
}
