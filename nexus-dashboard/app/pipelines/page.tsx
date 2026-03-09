"use client";

import { useEffect, useState } from "react";
import { getPipelines, getTemplates } from "@/lib/api";
import { PipelineCard } from "@/components/pipelines/PipelineCard";
import { CreatePipelineModal } from "@/components/pipelines/CreatePipelineModal";
import { AGENT_COLORS, AGENT_DISPLAY_NAMES, type Pipeline, type PipelineTemplate } from "@/lib/types";

const DEMO_PIPELINES: Pipeline[] = [
    {
        id: "p1p2p3p4-e5f6-7890-abcd-ef1234567890",
        name: "Content Pipeline",
        description: "End-to-end content generation: Research → Write → SEO Optimize. Autonomous research, article writing, and SEO optimization.",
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
    },
    {
        id: "p2p3p4p5-f6a7-8901-bcde-f12345678901",
        name: "Full Content Pipeline",
        description: "Complete content pipeline including publishing to Notion. Research → Write → SEO → Publish.",
        config_json: {
            name: "Full Content Pipeline",
            agents: ["research", "writer", "seo", "publisher"],
            nodes: [
                { agent_name: "research", depends_on: [], params: {} },
                { agent_name: "writer", depends_on: ["research"], params: {} },
                { agent_name: "seo", depends_on: ["writer"], params: {} },
                { agent_name: "publisher", depends_on: ["seo"], params: { platform: "notion" } },
            ],
            execution_mode: "sequential",
            quality_threshold: 0.6,
            max_retries: 2,
        },
        version: 1,
        created_by: "system",
        created_at: new Date(Date.now() - 172800000).toISOString(),
        updated_at: new Date(Date.now() - 172800000).toISOString(),
    },
    {
        id: "p3p4p5p6-a7b8-9012-cdef-123456789012",
        name: "Research Only",
        description: "Quick research brief on a given topic.",
        config_json: {
            name: "Research Only",
            agents: ["research"],
            nodes: [{ agent_name: "research", depends_on: [], params: { depth: "advanced" } }],
            execution_mode: "sequential",
            quality_threshold: 0.5,
            max_retries: 1,
        },
        version: 1,
        created_by: "system",
        created_at: new Date(Date.now() - 259200000).toISOString(),
        updated_at: new Date(Date.now() - 259200000).toISOString(),
    },
];

export default function PipelinesPage() {
    const [pipelines, setPipelines] = useState<Pipeline[]>(DEMO_PIPELINES);
    const [showCreate, setShowCreate] = useState(false);

    async function fetchPipelines() {
        try {
            const data = await getPipelines();
            if (data.length > 0) setPipelines(data);
        } catch { /* use demo */ }
    }

    useEffect(() => {
        fetchPipelines();
    }, []);

    return (
        <div className="space-y-6 animate-fade-in">
            <div className="flex items-center justify-between">
                <div>
                    <h1 className="page-title">Pipelines</h1>
                    <p className="description-text mt-1">{pipelines.length} configured pipelines</p>
                </div>
                <button
                    onClick={() => setShowCreate(true)}
                    className="rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#8B5CF6] px-5 py-2.5 text-xs font-semibold text-white transition-all hover:shadow-lg hover:shadow-[#3B82F630] hover:opacity-95"
                >
                    + New Pipeline
                </button>
            </div>

            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
                {pipelines.map((pipeline, i) => (
                    <div
                        key={pipeline.id}
                        className="animate-slide-in-up"
                        style={{ animationDelay: `${i * 80}ms` }}
                    >
                        <PipelineCard pipeline={pipeline} />
                    </div>
                ))}
            </div>

            <CreatePipelineModal
                isOpen={showCreate}
                onClose={() => setShowCreate(false)}
                onCreated={fetchPipelines}
            />
        </div>
    );
}
