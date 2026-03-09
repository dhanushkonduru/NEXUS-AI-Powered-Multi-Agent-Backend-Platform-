"use client";

import { useEffect, useState, use } from "react";
import { useRouter } from "next/navigation";
import { getPipeline, runPipeline, getRuns } from "@/lib/api";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { PipelineDAGViewer } from "@/components/pipelines/PipelineDAGViewer";
import { AGENT_COLORS, AGENT_DISPLAY_NAMES, type Pipeline, type PipelineRunListItem } from "@/lib/types";
import { formatDuration, shortId, timeAgo, formatTokens } from "@/lib/utils";

// Demo pipeline for offline use
const DEMO_PIPELINE: Pipeline = {
    id: "p1p2p3p4-e5f6-7890-abcd-ef1234567890",
    name: "Content Pipeline",
    description: "End-to-end content generation: Research → Write → SEO Optimize.",
    config_json: {
        name: "Content Pipeline",
        agents: ["research", "writer", "seo"],
        nodes: [
            { agent_name: "research", depends_on: [], params: { depth: "advanced" } },
            { agent_name: "writer", depends_on: ["research"], params: { min_word_count: 1000 } },
            { agent_name: "seo", depends_on: ["writer"], params: { target_keywords_count: 5 } },
        ],
        execution_mode: "sequential",
        quality_threshold: 0.6,
        max_retries: 2,
    },
    version: 1,
    created_by: "system",
    created_at: new Date(Date.now() - 86400000).toISOString(),
    updated_at: new Date(Date.now() - 86400000).toISOString(),
};

export default function PipelineDetailPage({ params }: { params: Promise<{ id: string }> }) {
    const { id: pipelineId } = use(params);
    const router = useRouter();
    const [pipeline, setPipeline] = useState<Pipeline | null>(null);
    const [runs, setRuns] = useState<PipelineRunListItem[]>([]);
    const [topic, setTopic] = useState("The future of AI agents in software engineering");
    const [showRunModal, setShowRunModal] = useState(false);
    const [isTriggering, setIsTriggering] = useState(false);

    useEffect(() => {
        async function fetchData() {
            try {
                const [p, r] = await Promise.allSettled([
                    getPipeline(pipelineId),
                    getRuns({ pipeline_id: pipelineId, page: 1, page_size: 10 }),
                ]);
                if (p.status === "fulfilled") setPipeline(p.value);
                else setPipeline(DEMO_PIPELINE);
                if (r.status === "fulfilled") setRuns(r.value);
            } catch {
                setPipeline(DEMO_PIPELINE);
            }
        }
        fetchData();
    }, [pipelineId]);

    async function handleTrigger() {
        setIsTriggering(true);
        try {
            const run = await runPipeline(pipelineId, { topic });
            router.push(`/runs/${run.id}`);
        } catch {
            setIsTriggering(false);
        }
    }

    const displayPipeline = pipeline || DEMO_PIPELINE;
    const agents = displayPipeline.config_json?.agents || ["research", "writer", "seo"];
    const name = displayPipeline.name || "Content Pipeline";

    return (
        <div className="space-y-6 animate-fade-in">
            {/* Header */}
            <div className="flex items-start justify-between">
                <div>
                    <h1 className="font-display text-xl font-bold text-[var(--text-primary)]">{name}</h1>
                    {displayPipeline.description && (
                        <p className="mt-1 text-sm text-[var(--text-muted)]">{displayPipeline.description}</p>
                    )}
                    <div className="mt-2 flex items-center gap-3 text-xs text-[var(--text-dim)]">
                        <span className="mono-data">ID: {shortId(pipelineId)}</span>
                        <span>•</span>
                        <span>v{displayPipeline.version || 1}</span>
                        <span>•</span>
                        <span>{timeAgo(displayPipeline.created_at)}</span>
                    </div>
                </div>
                <button
                    onClick={() => setShowRunModal(true)}
                    className="rounded-lg bg-gradient-to-r from-[#3B82F6] to-[#8B5CF6] px-5 py-2.5 text-sm font-semibold text-white transition-all hover:opacity-90 hover:shadow-lg hover:shadow-[#3B82F620]"
                >
                    ▶ Run Pipeline
                </button>
            </div>

            {/* DAG Viewer */}
            <PipelineDAGViewer pipeline={displayPipeline} />

            {/* Agent Sequence */}
            <div className="rounded-xl border border-[var(--border-color)] bg-[var(--bg-surface)] p-5">
                <h3 className="mb-4 text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                    Agent Sequence
                </h3>
                <div className="flex items-center gap-3 flex-wrap">
                    {agents.map((agent: string, i: number) => {
                        const colors = AGENT_COLORS[agent] || AGENT_COLORS.orchestrator;
                        const label = AGENT_DISPLAY_NAMES[agent] || agent;
                        return (
                            <div key={agent} className="flex items-center gap-3">
                                <div
                                    className="flex items-center gap-2 rounded-lg border px-4 py-3 transition-all hover:shadow-md"
                                    style={{
                                        borderColor: `${colors.color}40`,
                                        background: `${colors.color}10`,
                                    }}
                                >
                                    <div
                                        className="h-3 w-3 rounded-full"
                                        style={{ background: colors.color }}
                                    />
                                    <span className="text-sm font-medium" style={{ color: colors.color }}>
                                        {label}
                                    </span>
                                </div>
                                {i < agents.length - 1 && (
                                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="var(--text-dim)" strokeWidth="1.5">
                                        <path d="M9 18l6-6-6-6" strokeLinecap="round" strokeLinejoin="round" />
                                    </svg>
                                )}
                            </div>
                        );
                    })}
                </div>

                <div className="mt-4 grid grid-cols-3 gap-4">
                    <div className="rounded-lg bg-[var(--bg-elevated)] p-3">
                        <p className="text-[10px] text-[var(--text-dim)]">Quality Threshold</p>
                        <p className="mono-data text-sm font-bold text-[var(--text-primary)]">
                            {((displayPipeline.config_json?.quality_threshold || 0.6) * 100).toFixed(0)}%
                        </p>
                    </div>
                    <div className="rounded-lg bg-[var(--bg-elevated)] p-3">
                        <p className="text-[10px] text-[var(--text-dim)]">Max Retries</p>
                        <p className="mono-data text-sm font-bold text-[var(--text-primary)]">
                            {displayPipeline.config_json?.max_retries ?? 2}
                        </p>
                    </div>
                    <div className="rounded-lg bg-[var(--bg-elevated)] p-3">
                        <p className="text-[10px] text-[var(--text-dim)]">Mode</p>
                        <p className="mono-data text-sm font-bold text-[var(--text-primary)] capitalize">
                            {displayPipeline.config_json?.execution_mode || "sequential"}
                        </p>
                    </div>
                </div>
            </div>

            {/* Run History */}
            <div className="rounded-xl border border-[var(--border-color)] bg-[var(--bg-surface)] overflow-hidden">
                <div className="border-b border-[var(--border-color)] px-5 py-4">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-primary)]">
                        Run History
                    </h3>
                </div>
                {runs.length === 0 ? (
                    <div className="flex flex-col items-center justify-center py-12 text-center">
                        <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-[#3B82F615] text-xl">
                            🚀
                        </div>
                        <p className="text-sm text-[var(--text-muted)]">No runs yet</p>
                        <p className="mt-1 text-xs text-[var(--text-dim)]">
                            Click &quot;Run Pipeline&quot; to start
                        </p>
                    </div>
                ) : (
                    <div className="divide-y divide-[var(--border-subtle)]">
                        {runs.map((run) => (
                            <a
                                key={run.id}
                                href={`/runs/${run.id}`}
                                className="group flex items-center justify-between px-5 py-3 transition-colors hover:bg-[var(--bg-elevated)]"
                            >
                                <div className="flex items-center gap-3">
                                    <span className="mono-data text-xs text-[#3B82F6]">{shortId(run.id)}</span>
                                    <StatusBadge status={run.status} size="sm" />
                                </div>
                                <div className="flex items-center gap-4 text-xs text-[var(--text-muted)]">
                                    <span className="mono-data">
                                        {run.total_duration_ms > 0 ? formatDuration(run.total_duration_ms) : "—"}
                                    </span>
                                    <span className="mono-data">
                                        {run.total_tokens_used > 0 ? formatTokens(run.total_tokens_used) : "—"}
                                    </span>
                                    <span>{timeAgo(run.created_at)}</span>
                                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="var(--text-dim)" strokeWidth="1.5" className="opacity-0 group-hover:opacity-100 transition-opacity">
                                        <path d="M9 18l6-6-6-6" strokeLinecap="round" strokeLinejoin="round" />
                                    </svg>
                                </div>
                            </a>
                        ))}
                    </div>
                )}
            </div>

            {/* Run Modal */}
            {showRunModal && (
                <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm">
                    <div className="w-full max-w-md rounded-2xl border border-[var(--border-color)] bg-[var(--bg-elevated)] p-6 animate-slide-in-up">
                        <div className="flex items-center justify-between mb-4">
                            <h2 className="font-display text-lg font-bold text-[var(--text-primary)]">
                                Run Pipeline
                            </h2>
                            <button
                                onClick={() => setShowRunModal(false)}
                                className="text-[var(--text-muted)] hover:text-[var(--text-primary)] transition-colors"
                            >
                                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                                    <path d="M18 6L6 18M6 6l12 12" strokeLinecap="round" strokeLinejoin="round" />
                                </svg>
                            </button>
                        </div>

                        <p className="text-xs text-[var(--text-muted)] mb-3">
                            Pipeline: <span className="text-[var(--text-primary)] font-medium">{name}</span>
                        </p>

                        <div className="mb-4">
                            <label className="text-xs font-medium text-[var(--text-muted)] mb-1.5 block">
                                Topic
                            </label>
                            <input
                                value={topic}
                                onChange={(e) => setTopic(e.target.value)}
                                onKeyDown={(e) => e.key === "Enter" && handleTrigger()}
                                className="w-full rounded-lg border border-[var(--border-color)] bg-[var(--bg-surface)] px-3 py-2.5 text-sm text-[var(--text-primary)] focus:border-[#3B82F6] focus:outline-none placeholder:text-[var(--text-dim)]"
                                placeholder="Enter a topic..."
                                autoFocus
                            />
                        </div>
                        <div className="flex gap-3">
                            <button
                                onClick={() => setShowRunModal(false)}
                                className="flex-1 rounded-lg border border-[var(--border-color)] py-2 text-sm text-[var(--text-muted)] hover:bg-[var(--bg-surface)] transition-colors"
                            >
                                Cancel
                            </button>
                            <button
                                onClick={handleTrigger}
                                disabled={isTriggering || !topic.trim()}
                                className="flex-1 rounded-lg bg-gradient-to-r from-[#3B82F6] to-[#8B5CF6] py-2 text-sm font-semibold text-white transition-all hover:opacity-90 disabled:opacity-40 disabled:cursor-not-allowed"
                            >
                                {isTriggering ? (
                                    <span className="flex items-center justify-center gap-2">
                                        <svg className="h-3 w-3 animate-spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3">
                                            <circle cx="12" cy="12" r="10" className="opacity-25" />
                                            <path d="M4 12a8 8 0 018-8" className="opacity-75" />
                                        </svg>
                                        Starting…
                                    </span>
                                ) : (
                                    "▶ Start Run"
                                )}
                            </button>
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
}
