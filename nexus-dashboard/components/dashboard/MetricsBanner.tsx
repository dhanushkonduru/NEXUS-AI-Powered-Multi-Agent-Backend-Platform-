"use client";

import { useEffect, useRef, useState } from "react";
import { formatDuration, formatTokens, formatCost } from "@/lib/utils";

interface MetricsBannerProps {
    totalRuns: number;
    avgDuration: number;
    successRate: number;
    tokensToday: number;
    runsToday?: number;
    durationDelta?: number;
    estimatedCost?: number;
}

function useCountUp(target: number, duration = 800) {
    const [value, setValue] = useState(0);
    const rafRef = useRef<number>(0);

    useEffect(() => {
        const start = performance.now();
        function tick(now: number) {
            const elapsed = now - start;
            const progress = Math.min(elapsed / duration, 1);
            const eased = 1 - Math.pow(1 - progress, 3);
            setValue(Math.round(eased * target));
            if (progress < 1) rafRef.current = requestAnimationFrame(tick);
        }
        rafRef.current = requestAnimationFrame(tick);
        return () => cancelAnimationFrame(rafRef.current);
    }, [target, duration]);

    return value;
}

/** Tiny inline SVG sparkline — no Recharts dependency needed */
function Sparkline({ data, color, height = 32 }: { data: number[]; color: string; height?: number }) {
    if (data.length < 2) return null;

    const width = 80;
    const max = Math.max(...data);
    const min = Math.min(...data);
    const range = max - min || 1;

    const points = data
        .map((v, i) => {
            const x = (i / (data.length - 1)) * width;
            const y = height - ((v - min) / range) * (height - 4) - 2;
            return `${x},${y}`;
        })
        .join(" ");

    return (
        <svg width={width} height={height} className="opacity-60 group-hover:opacity-100 transition-opacity">
            <defs>
                <linearGradient id={`spark-fill-${color.replace("#", "")}`} x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor={color} stopOpacity="0.3" />
                    <stop offset="100%" stopColor={color} stopOpacity="0" />
                </linearGradient>
            </defs>
            <polyline
                fill="none"
                stroke={color}
                strokeWidth="1.5"
                strokeLinecap="round"
                strokeLinejoin="round"
                points={points}
            />
            {/* Fill area under the line */}
            <polygon
                fill={`url(#spark-fill-${color.replace("#", "")})`}
                points={`0,${height} ${points} ${width},${height}`}
            />
        </svg>
    );
}

// Mock 7-day trend data generators
function generateTrend(base: number, variance: number): number[] {
    return Array.from({ length: 7 }, (_, i) =>
        Math.max(0, base + (Math.sin(i * 0.8) * variance + (i * variance * 0.1)))
    );
}

interface MetricCardProps {
    label: string;
    value: string;
    subtext: string;
    subtextColor?: string;
    accentColor: string;
    sparkData: number[];
}

function MetricCard({ label, value, subtext, subtextColor, accentColor, sparkData }: MetricCardProps) {
    return (
        <div
            className="nx-card nx-card-accent group p-5"
            style={{ "--accent-color": accentColor } as React.CSSProperties}
        >
            <div className="flex items-start justify-between">
                <div className="flex-1">
                    <p className="section-header">{label}</p>
                    <p className="data-value mt-2 text-2xl font-bold text-[var(--text-primary)]">{value}</p>
                    <p className="mt-1 text-xs" style={{ color: subtextColor || "var(--text-muted)" }}>{subtext}</p>
                </div>
                <div className="flex-shrink-0 mt-1">
                    <Sparkline data={sparkData} color={accentColor} height={36} />
                </div>
            </div>
        </div>
    );
}

export function MetricsBanner({
    totalRuns,
    avgDuration,
    successRate,
    tokensToday,
    runsToday = 0,
    durationDelta = 0,
    estimatedCost = 0,
}: MetricsBannerProps) {
    const countRuns = useCountUp(totalRuns);
    const countRate = useCountUp(Math.round(successRate * 10)) / 10;
    const countTokens = useCountUp(tokensToday);

    const durationSign = durationDelta < 0 ? "" : "+";
    const durationColor = durationDelta <= 0 ? "#10B981" : "#EF4444";
    const rateLabel = successRate >= 90 ? "Excellent" : successRate >= 70 ? "Good" : "Needs attention";
    const rateColor = successRate >= 90 ? "#10B981" : successRate >= 70 ? "#F59E0B" : "#EF4444";

    return (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <MetricCard
                label="Total Runs"
                value={countRuns.toLocaleString()}
                subtext={`+${runsToday} today ↑`}
                subtextColor="#10B981"
                accentColor="#3B82F6"
                sparkData={generateTrend(totalRuns / 7, totalRuns * 0.05)}
            />
            <MetricCard
                label="Avg Duration"
                value={formatDuration(avgDuration)}
                subtext={`${durationSign}${formatDuration(Math.abs(durationDelta))} vs avg ${durationDelta <= 0 ? "↓" : "↑"}`}
                subtextColor={durationColor}
                accentColor="#06B6D4"
                sparkData={generateTrend(avgDuration / 1000, avgDuration * 0.002)}
            />
            <MetricCard
                label="Success Rate"
                value={`${countRate.toFixed(1)}%`}
                subtext={rateLabel}
                subtextColor={rateColor}
                accentColor="#10B981"
                sparkData={generateTrend(successRate, 3)}
            />
            <MetricCard
                label="Tokens Today"
                value={formatTokens(countTokens)}
                subtext={`${formatCost(estimatedCost)} est.`}
                subtextColor="var(--text-muted)"
                accentColor="#8B5CF6"
                sparkData={generateTrend(tokensToday / 7, tokensToday * 0.08)}
            />
        </div>
    );
}
