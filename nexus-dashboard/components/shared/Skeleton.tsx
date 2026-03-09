"use client";

import { cn } from "@/lib/utils";

interface SkeletonProps {
    className?: string;
    count?: number;
    variant?: "text" | "card" | "metric" | "table-row" | "circle";
}

function SkeletonPulse({ className }: { className?: string }) {
    return <div className={cn("animate-shimmer rounded-md", className)} />;
}

export function Skeleton({ className, count = 1, variant = "text" }: SkeletonProps) {
    const items = Array.from({ length: count }, (_, i) => i);

    if (variant === "metric") {
        return (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                {items.map((i) => (
                    <div key={i} className="rounded-xl border border-[var(--border-color)] bg-[var(--bg-surface)] p-5">
                        <SkeletonPulse className="h-3 w-24 mb-3" />
                        <SkeletonPulse className="h-8 w-32 mb-2" />
                        <SkeletonPulse className="h-3 w-20" />
                    </div>
                ))}
            </div>
        );
    }

    if (variant === "card") {
        return (
            <div className={cn("space-y-4", className)}>
                {items.map((i) => (
                    <div key={i} className="rounded-xl border border-[var(--border-color)] bg-[var(--bg-surface)] p-5">
                        <div className="flex items-center gap-3 mb-4">
                            <SkeletonPulse className="h-8 w-8 rounded-lg" />
                            <div className="space-y-2 flex-1">
                                <SkeletonPulse className="h-4 w-32" />
                                <SkeletonPulse className="h-3 w-20" />
                            </div>
                            <SkeletonPulse className="h-5 w-20 rounded-full" />
                        </div>
                        <SkeletonPulse className="h-1.5 w-full rounded-full mb-3" />
                        <div className="space-y-1.5">
                            <SkeletonPulse className="h-3 w-full" />
                            <SkeletonPulse className="h-3 w-4/5" />
                            <SkeletonPulse className="h-3 w-3/5" />
                        </div>
                    </div>
                ))}
            </div>
        );
    }

    if (variant === "table-row") {
        return (
            <div className="rounded-xl border border-[var(--border-color)] bg-[var(--bg-surface)] overflow-hidden">
                <div className="border-b border-[var(--border-color)] px-5 py-4">
                    <SkeletonPulse className="h-4 w-28" />
                </div>
                {items.map((i) => (
                    <div key={i} className="flex items-center gap-4 border-b border-[var(--border-subtle)] px-5 py-3">
                        <SkeletonPulse className="h-3 w-16" />
                        <SkeletonPulse className="h-5 w-20 rounded-full" />
                        <div className="flex-1" />
                        <SkeletonPulse className="h-3 w-12" />
                        <SkeletonPulse className="h-3 w-12" />
                        <SkeletonPulse className="h-3 w-16" />
                    </div>
                ))}
            </div>
        );
    }

    if (variant === "circle") {
        return (
            <div className="flex gap-3 items-center">
                {items.map((i) => (
                    <SkeletonPulse key={i} className={cn("rounded-full", className || "h-10 w-10")} />
                ))}
            </div>
        );
    }

    // Default: text lines
    return (
        <div className={cn("space-y-2", className)}>
            {items.map((i) => (
                <SkeletonPulse
                    key={i}
                    className={cn(
                        "h-3",
                        i === items.length - 1 ? "w-3/5" : "w-full"
                    )}
                />
            ))}
        </div>
    );
}

/* ── Dashboard Skeleton ─────────────────────────────────── */
export function DashboardSkeleton() {
    return (
        <div className="space-y-6">
            <Skeleton variant="metric" count={4} />
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
                <div className="lg:col-span-3">
                    <Skeleton variant="card" count={2} />
                </div>
                <div className="lg:col-span-2">
                    <Skeleton variant="card" count={1} />
                </div>
            </div>
            <Skeleton variant="table-row" count={5} />
        </div>
    );
}

/* ── Run Page Skeleton ──────────────────────────────────── */
export function RunPageSkeleton() {
    return (
        <div className="space-y-6">
            <div className="flex items-center gap-3">
                <SkeletonPulse className="h-6 w-64" />
                <SkeletonPulse className="h-5 w-20 rounded-full" />
            </div>
            <div className="rounded-xl border border-[var(--border-color)] bg-[var(--bg-surface)] p-5">
                <div className="flex items-center gap-4">
                    <Skeleton variant="circle" count={3} />
                </div>
            </div>
            <Skeleton variant="card" count={3} />
        </div>
    );
}
