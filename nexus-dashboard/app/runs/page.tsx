"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { getRuns } from "@/lib/api";
import { StatusBadge } from "@/components/shared/StatusBadge";
import type { PipelineRunListItem } from "@/lib/types";
import { formatDuration, shortId, timeAgo, formatTokens } from "@/lib/utils";

const DEMO_RUNS: PipelineRunListItem[] = [
    {
        id: "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
        pipeline_id: "p1",
        status: "RUNNING",
        started_at: new Date(Date.now() - 15000).toISOString(),
        completed_at: null,
        total_tokens_used: 3200,
        total_duration_ms: 15000,
        created_at: new Date(Date.now() - 15000).toISOString(),
    },
    {
        id: "b2c3d4e5-f6a7-8901-bcde-f12345678901",
        pipeline_id: "p1",
        status: "COMPLETED",
        started_at: new Date(Date.now() - 300000).toISOString(),
        completed_at: new Date(Date.now() - 253000).toISOString(),
        total_tokens_used: 12847,
        total_duration_ms: 47200,
        created_at: new Date(Date.now() - 300000).toISOString(),
    },
    {
        id: "c3d4e5f6-a7b8-9012-cdef-123456789012",
        pipeline_id: "p1",
        status: "COMPLETED",
        started_at: new Date(Date.now() - 600000).toISOString(),
        completed_at: new Date(Date.now() - 557000).toISOString(),
        total_tokens_used: 9234,
        total_duration_ms: 43100,
        created_at: new Date(Date.now() - 600000).toISOString(),
    },
    {
        id: "d4e5f6a7-b8c9-0123-defa-234567890123",
        pipeline_id: "p1",
        status: "FAILED",
        started_at: new Date(Date.now() - 900000).toISOString(),
        completed_at: new Date(Date.now() - 888000).toISOString(),
        total_tokens_used: 1205,
        total_duration_ms: 12400,
        created_at: new Date(Date.now() - 900000).toISOString(),
    },
];

export default function RunsPage() {
    const [runs, setRuns] = useState<PipelineRunListItem[]>(DEMO_RUNS);

    useEffect(() => {
        async function fetchData() {
            try {
                const data = await getRuns({ page: 1, page_size: 20 });
                if (data.length > 0) setRuns(data);
            } catch { /* use demo */ }
        }
        fetchData();
    }, []);

    return (
        <div className="space-y-6 animate-fade-in">
            <div className="flex items-center justify-between">
                <h1 className="font-display text-xl font-bold text-[var(--text-primary)]">Pipeline Runs</h1>
                <span className="text-xs text-[var(--text-muted)]">{runs.length} runs</span>
            </div>

            <div className="space-y-2">
                {runs.map((run, i) => (
                    <Link
                        key={run.id}
                        href={`/runs/${run.id}`}
                        className="group flex items-center gap-4 rounded-xl border border-[var(--border-color)] bg-[var(--bg-surface)] p-4 transition-all hover:border-[var(--border-color)] hover:bg-[var(--bg-elevated)] animate-slide-in-up"
                        style={{ animationDelay: `${i * 50}ms` }}
                    >
                        <div className="flex-1 min-w-0">
                            <div className="flex items-center gap-2">
                                <span className="mono-data text-sm text-[#3B82F6]">{shortId(run.id)}</span>
                                <StatusBadge status={run.status} size="sm" />
                            </div>
                            <p className="mt-1 text-xs text-[var(--text-dim)]">{timeAgo(run.created_at)}</p>
                        </div>
                        <div className="flex items-center gap-6 text-right">
                            <div>
                                <p className="mono-data text-xs text-[var(--text-muted)]">
                                    {run.total_duration_ms > 0 ? formatDuration(run.total_duration_ms) : "—"}
                                </p>
                                <p className="text-[10px] text-[var(--text-dim)]">Duration</p>
                            </div>
                            <div>
                                <p className="mono-data text-xs text-[var(--text-muted)]">
                                    {run.total_tokens_used > 0 ? formatTokens(run.total_tokens_used) : "—"}
                                </p>
                                <p className="text-[10px] text-[var(--text-dim)]">Tokens</p>
                            </div>
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="var(--text-dim)" strokeWidth="1.5" className="opacity-0 group-hover:opacity-100 transition-opacity">
                                <path d="M9 18l6-6-6-6" strokeLinecap="round" strokeLinejoin="round" />
                            </svg>
                        </div>
                    </Link>
                ))}
            </div>
        </div>
    );
}
