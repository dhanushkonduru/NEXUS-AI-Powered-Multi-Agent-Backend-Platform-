"use client";

import { useEffect, useState } from "react";
import { getRuns } from "@/lib/api";
import type { RunStatus } from "@/lib/types";
import { DashboardSkeleton } from "@/components/shared/Skeleton";
import { StatCard } from "@/components/dashboard/StatCard";
import { ActiveRunsPanel } from "@/components/dashboard/ActiveRunsPanel";
import { SystemHealthPanel } from "@/components/dashboard/SystemHealthPanel";
import { RecentRunsTable } from "@/components/dashboard/RecentRunsTable";
import { formatDuration, formatTokens } from "@/lib/utils";

const DEMO_METRICS = {
  totalRuns: 1247,
  avgDuration: 47300,
  successRate: 94.2,
  tokensToday: 2400000,
};

const now = Date.now();

const DEMO_ACTIVE_RUNS = [
  {
    id: "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    topic: "The future of AI agents in software engineering",
    currentAgent: "writer",
    agents: ["research", "writer", "seo"],
    startedAt: new Date(now - 32000).toISOString(),
  },
];

const DEMO_RECENT_RUNS = [
  { id: "b2c3d4e5-f6a7-8901-bcde-f12345678901", topic: "AI agents in software development", pipeline: "Content Pipeline", status: "COMPLETED" as RunStatus, agents: ["research", "writer", "seo"], duration_ms: 47200, tokens: 12847, quality: 0.87, created_at: new Date(now - 300000).toISOString() },
  { id: "a1b2c3d4-e5f6-7890-abcd-ef1234567890", topic: "The future of AI agents", pipeline: "Content Pipeline", status: "RUNNING" as RunStatus, agents: ["research", "writer", "seo"], duration_ms: 15000, tokens: 3200, quality: undefined, created_at: new Date(now - 15000).toISOString() },
  { id: "c3d4e5f6-a7b8-9012-cdef-123456789012", topic: "Machine learning ops best practices", pipeline: "Content Pipeline", status: "COMPLETED" as RunStatus, agents: ["research", "writer", "seo"], duration_ms: 43100, tokens: 9234, quality: 0.82, created_at: new Date(now - 600000).toISOString() },
  { id: "d4e5f6a7-b8c9-0123-defa-234567890123", topic: "Kubernetes scaling strategies", pipeline: "Content Pipeline", status: "FAILED" as RunStatus, agents: ["research", "writer", "seo"], duration_ms: 12400, tokens: 1205, quality: undefined, created_at: new Date(now - 900000).toISOString() },
  { id: "e5f6a7b8-c9d0-1234-efab-345678901234", topic: "Serverless architecture patterns", pipeline: "Full Pipeline", status: "COMPLETED" as RunStatus, agents: ["research", "writer", "seo", "publisher"], duration_ms: 42100, tokens: 15320, quality: 0.91, created_at: new Date(now - 1200000).toISOString() },
];

const DEMO_HEALTH = [
  { name: "API Gateway", status: "online" as const, detail: "ONLINE" },
  { name: "Celery Workers", status: "online" as const, detail: "4 workers" },
  { name: "Redis", status: "online" as const, detail: "0.2ms" },
  { name: "PostgreSQL", status: "online" as const, detail: "ready" },
  { name: "Research Agent", status: "online" as const, detail: "ready" },
  { name: "Writer Agent", status: "online" as const, detail: "ready" },
  { name: "SEO Agent", status: "online" as const, detail: "ready" },
  { name: "Publisher Agent", status: "online" as const, detail: "ready" },
];

function trendData(base: number): number[] {
  return Array.from({ length: 8 }, (_, i) => Math.max(1, base + Math.sin(i * 0.8) * base * 0.15));
}

export default function DashboardPage() {
  const [loading, setLoading] = useState(true);
  const [recentRuns, setRecentRuns] = useState(DEMO_RECENT_RUNS);

  useEffect(() => {
    async function fetchData() {
      try {
        const runs = await getRuns({ page: 1, page_size: 20 });
        if (runs.length > 0) {
          setRecentRuns(
            runs.map((r) => ({
              id: r.id,
              topic: "",
              pipeline: "",
              status: r.status,
              agents: [],
              duration_ms: r.total_duration_ms,
              tokens: r.total_tokens_used,
              quality: undefined,
              created_at: r.created_at,
            }))
          );
        }
      } catch {
        // Use demo data.
      } finally {
        setLoading(false);
      }
    }
    fetchData();
  }, []);

  if (loading) {
    return <DashboardSkeleton />;
  }

  return (
    <div style={{ width: "100%" }}>
      <div style={{ marginBottom: "28px" }}>
        <p className="section-label" style={{ marginBottom: "6px", fontSize: "10px", letterSpacing: "0.15em" }}>
          Orchestration Overview
        </p>
        <h1 className="page-title">Dashboard</h1>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4" style={{ marginBottom: "20px", width: "100%" }}>
        <StatCard
          label="Total Runs"
          value={DEMO_METRICS.totalRuns.toLocaleString()}
          trendText="+12% this week"
          trend="up"
          color="#3B82F6"
          sparkData={trendData(DEMO_METRICS.totalRuns / 10)}
        />
        <StatCard
          label="Avg Duration"
          value={formatDuration(DEMO_METRICS.avgDuration)}
          trendText="-6% faster"
          trend="down"
          color="#06B6D4"
          sparkData={trendData(DEMO_METRICS.avgDuration / 1000)}
        />
        <StatCard
          label="Success Rate"
          value={`${DEMO_METRICS.successRate.toFixed(1)}%`}
          trendText="+1.9% quality"
          trend="up"
          color="#10B981"
          sparkData={trendData(DEMO_METRICS.successRate)}
        />
        <StatCard
          label="Tokens Today"
          value={formatTokens(DEMO_METRICS.tokensToday)}
          trendText="+8% usage"
          trend="up"
          color="#8B5CF6"
          sparkData={trendData(DEMO_METRICS.tokensToday / 100000)}
        />
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1fr)_320px]" style={{ marginBottom: "20px", alignItems: "start" }}>
        <ActiveRunsPanel runs={DEMO_ACTIVE_RUNS} />
        <SystemHealthPanel items={DEMO_HEALTH} />
      </div>

      <RecentRunsTable runs={recentRuns} />
    </div>
  );
}
