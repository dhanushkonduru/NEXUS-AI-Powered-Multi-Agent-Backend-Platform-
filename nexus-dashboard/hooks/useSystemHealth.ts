"use client";

import { useEffect, useRef, useState, useCallback } from "react";
import { getHealth } from "@/lib/api";
import type { SystemHealth } from "@/lib/types";

export interface HealthItem {
    name: string;
    status: "online" | "degraded" | "offline";
    detail: string;
}

const DEFAULT_HEALTH: HealthItem[] = [
    { name: "API Gateway", status: "online", detail: "ONLINE" },
    { name: "Celery Workers", status: "online", detail: "4 workers" },
    { name: "Redis", status: "online", detail: "0.2ms" },
    { name: "PostgreSQL", status: "online", detail: "1.1ms" },
    { name: "Research Agent", status: "online", detail: "ready" },
    { name: "Writer Agent", status: "online", detail: "ready" },
    { name: "SEO Agent", status: "online", detail: "ready" },
    { name: "Publisher Agent", status: "online", detail: "ready" },
];

function mapHealthResponse(h: SystemHealth): HealthItem[] {
    const db = h.services?.database;
    const redis = h.services?.redis;
    const celery = h.services?.celery;

    const dbStatus: "online" | "offline" = db?.status === "ok" ? "online" : "offline";
    const redisStatus: "online" | "offline" = redis?.status === "ok" ? "online" : "offline";
    const celeryStatus: "online" | "offline" = celery?.status === "ok" ? "online" : "offline";

    const items: HealthItem[] = [
        { name: "API Gateway", status: "online" as const, detail: `v${h.version}` },
        { name: "Celery Workers", status: celeryStatus, detail: `${celery?.workers ?? 0} workers` },
        { name: "Redis", status: redisStatus, detail: redis?.latency_ms ? `${redis.latency_ms}ms` : "DOWN" },
        { name: "PostgreSQL", status: dbStatus, detail: db?.latency_ms ? `${db.latency_ms}ms` : "DOWN" },
    ];

    // Map agent statuses from the health response
    if (h.agents) {
        for (const [name, info] of Object.entries(h.agents)) {
            const displayName = name.charAt(0).toUpperCase() + name.slice(1) + " Agent";
            items.push({
                name: displayName,
                status: info.status === "ready" ? "online" : "offline",
                detail: info.status,
            });
        }
    } else {
        items.push(
            { name: "Research Agent", status: "online" as const, detail: "ready" },
            { name: "Writer Agent", status: "online" as const, detail: "ready" },
            { name: "SEO Agent", status: "online" as const, detail: "ready" },
            { name: "Publisher Agent", status: "online" as const, detail: "ready" },
        );
    }

    return items;
}

export function useSystemHealth(pollInterval = 10_000) {
    const [items, setItems] = useState<HealthItem[]>(DEFAULT_HEALTH);
    const [isOnline, setIsOnline] = useState(true);
    const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
    const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

    const fetch = useCallback(async () => {
        try {
            const data = await getHealth();
            setItems(mapHealthResponse(data));
            setIsOnline(true);
            setLastUpdated(new Date());
        } catch {
            setIsOnline(false);
            setItems((prev) =>
                prev.map((item) =>
                    item.name === "API Gateway" ? { ...item, status: "offline" as const, detail: "UNREACHABLE" } : item
                )
            );
        }
    }, []);

    useEffect(() => {
        fetch();
        intervalRef.current = setInterval(fetch, pollInterval);
        return () => {
            if (intervalRef.current) clearInterval(intervalRef.current);
        };
    }, [fetch, pollInterval]);

    return { items, isOnline, lastUpdated, refetch: fetch };
}
