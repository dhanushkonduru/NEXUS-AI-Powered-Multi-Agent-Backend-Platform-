"use client";

interface HealthItem {
    name: string;
    status: "online" | "degraded" | "offline";
    detail: string;
}

interface SystemHealthGridProps {
    items: HealthItem[];
}

const statusColors = {
    online: "#10B981",
    degraded: "#F59E0B",
    offline: "#EF4444",
};

const SERVICE_ICONS: Record<string, string> = {
    "API Gateway": "🌐",
    "Celery Workers": "⚡",
    "Redis": "🔴",
    "PostgreSQL": "🐘",
    "Research Agent": "🔬",
    "Writer Agent": "✍️",
    "SEO Agent": "📈",
    "Publisher Agent": "🚀",
};

export function SystemHealthGrid({ items }: SystemHealthGridProps) {
    const allOnline = items.every((i) => i.status === "online");

    return (
        <div className="nx-card overflow-hidden h-full">
            <div className="nx-card-header flex items-center justify-between">
                <h3 className="section-header text-[var(--text-primary)]">
                    System Health
                </h3>
                <span className={`status-badge ${allOnline ? "status-badge-ready" : "status-badge-failed"}`}>
                    <span className="status-dot status-dot-pulse" />
                    {allOnline ? "ALL OK" : "ISSUES"}
                </span>
            </div>
            <div className="divide-y divide-[var(--border-subtle)]">
                {items.map((item) => {
                    const color = statusColors[item.status];
                    const icon = SERVICE_ICONS[item.name] || "•";
                    return (
                        <div
                            key={item.name}
                            className="flex items-center justify-between px-5 py-2.5 transition-colors hover:bg-[var(--bg-elevated)]"
                        >
                            <span className="flex items-center gap-2 text-xs text-[var(--text-muted)]">
                                <span className="text-sm">{icon}</span>
                                {item.name}
                            </span>
                            <span className="flex items-center gap-2 mono-data text-xs font-medium" style={{ color }}>
                                <span
                                    className="inline-block h-2 w-2 rounded-full"
                                    style={{
                                        background: color,
                                        boxShadow: `0 0 6px ${color}50`,
                                    }}
                                />
                                {item.detail}
                            </span>
                        </div>
                    );
                })}
            </div>
        </div>
    );
}
