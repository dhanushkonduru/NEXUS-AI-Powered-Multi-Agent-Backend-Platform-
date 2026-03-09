"use client";

import { cn } from "@/lib/utils";

interface LiveIndicatorProps {
    color?: string;
    size?: "sm" | "md" | "lg";
    label?: string;
    className?: string;
}

export function LiveIndicator({
    color = "#10B981",
    size = "md",
    label,
    className,
}: LiveIndicatorProps) {
    const dotSize = { sm: 6, md: 8, lg: 10 }[size];

    return (
        <span className={cn("inline-flex items-center gap-1.5", className)}>
            <span className="relative flex">
                <span
                    className="absolute inline-flex h-full w-full animate-ping rounded-full opacity-40"
                    style={{ background: color }}
                />
                <span
                    className="relative inline-flex rounded-full"
                    style={{
                        width: dotSize,
                        height: dotSize,
                        background: color,
                    }}
                />
            </span>
            {label && (
                <span className="text-xs font-medium" style={{ color }}>
                    {label}
                </span>
            )}
        </span>
    );
}
