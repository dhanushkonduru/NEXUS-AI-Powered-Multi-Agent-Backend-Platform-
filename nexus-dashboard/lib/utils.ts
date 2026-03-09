import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
    return twMerge(clsx(inputs));
}

export function formatDuration(ms: number): string {
    if (ms < 1000) return `${ms}ms`;
    const seconds = ms / 1000;
    if (seconds < 60) return `${seconds.toFixed(1)}s`;
    const min = Math.floor(seconds / 60);
    const sec = Math.round(seconds % 60);
    return `${min}m ${sec}s`;
}

export function formatTokens(count: number): string {
    if (count < 1000) return count.toString();
    if (count < 1_000_000) return `${(count / 1000).toFixed(1)}K`;
    return `${(count / 1_000_000).toFixed(1)}M`;
}

export function formatCost(value: number): string {
    // If < 1000, treat as dollar amount; if >= 1000 treat as token count
    if (value < 1000) return `$${value.toFixed(2)}`;
    // GPT-4o pricing approximation: ~$2.50 per 1M input + $10 per 1M output
    const estimatedCost = (value / 1_000_000) * 5;
    return `$${estimatedCost.toFixed(2)}`;
}

export function truncate(str: string, maxLen: number): string {
    if (str.length <= maxLen) return str;
    return str.slice(0, maxLen - 1) + "…";
}

export function shortId(id: string): string {
    return id.slice(0, 8);
}

export function timeAgo(date: string | Date): string {
    const now = new Date();
    const d = typeof date === "string" ? new Date(date) : date;
    const diffMs = now.getTime() - d.getTime();
    const diffSec = Math.floor(diffMs / 1000);
    if (diffSec < 10) return "just now";
    if (diffSec < 60) return `${diffSec}s ago`;
    const diffMin = Math.floor(diffSec / 60);
    if (diffMin < 60) return `${diffMin}m ago`;
    const diffHr = Math.floor(diffMin / 60);
    if (diffHr < 24) return `${diffHr}h ago`;
    const diffDay = Math.floor(diffHr / 24);
    return `${diffDay}d ago`;
}

export function qualityColor(score: number): string {
    if (score >= 0.8) return "#10B981";
    if (score >= 0.6) return "#3B82F6";
    if (score >= 0.4) return "#F59E0B";
    return "#EF4444";
}

export function qualityLabel(score: number): string {
    if (score >= 0.9) return "Excellent";
    if (score >= 0.7) return "Good";
    if (score >= 0.5) return "Fair";
    if (score >= 0.3) return "Low";
    return "Poor";
}
