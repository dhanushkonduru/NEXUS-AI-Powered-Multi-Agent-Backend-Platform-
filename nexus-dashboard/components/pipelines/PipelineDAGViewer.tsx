"use client";

import { useMemo, useState } from "react";
import {
    ReactFlow,
    Background,
    MiniMap,
    type Node,
    type Edge,
    MarkerType,
    Handle,
    Position,
    type NodeProps,
    BackgroundVariant,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { AGENT_COLORS, AGENT_DISPLAY_NAMES, type Pipeline } from "@/lib/types";
import { cn, formatDuration } from "@/lib/utils";

const AGENT_ICONS: Record<string, string> = {
    research: "🔬",
    writer: "✍️",
    seo: "📈",
    publisher: "🚀",
};

/* ── Custom Node — Agent ───────────────────────────────── */
interface AgentNodeData {
    label: string;
    agentKey: string;
    color: string;
    avgDuration?: number;
    successRate?: number;
    icon?: string;
    [key: string]: unknown;
}

function AgentNode({ data }: NodeProps<Node<AgentNodeData>>) {
    const { label, color, avgDuration, successRate, icon } = data;
    const [hovered, setHovered] = useState(false);

    return (
        <div
            className="rounded-xl border-2 bg-gradient-to-b from-[#13131C] to-[var(--bg-surface)] px-5 py-4 text-center transition-all duration-300"
            style={{
                borderColor: `${color}60`,
                boxShadow: hovered
                    ? `0 0 30px ${color}25, 0 4px 20px rgba(0,0,0,0.5)`
                    : `0 0 16px -4px ${color}20`,
                minWidth: 170,
            }}
            onMouseEnter={() => setHovered(true)}
            onMouseLeave={() => setHovered(false)}
        >
            <Handle type="target" position={Position.Left} className="!bg-transparent !border-0 !w-0 !h-0" />

            {/* Agent icon */}
            <div
                className="mx-auto mb-2 flex h-8 w-8 items-center justify-center rounded-lg text-lg"
                style={{ background: `${color}15` }}
            >
                {icon || "◈"}
            </div>

            <p className="text-xs font-bold uppercase tracking-[0.12em]" style={{ color }}>
                {label}
            </p>

            <div className="mt-2 flex items-center justify-center gap-3 text-[10px] text-[var(--text-muted)]">
                {avgDuration != null && avgDuration > 0 && (
                    <span className="mono-data">{formatDuration(avgDuration)}</span>
                )}
                {successRate != null && (
                    <span className="mono-data font-medium" style={{ color: successRate > 90 ? "#10B981" : "#F59E0B" }}>
                        {successRate.toFixed(0)}%
                    </span>
                )}
            </div>

            {/* Tooltip with last 5 runs avg quality */}
            {hovered && (
                <div className="absolute -bottom-14 left-1/2 -translate-x-1/2 z-10 animate-fade-in">
                    <div className="bg-[var(--bg-elevated)] border border-[var(--border-color)] rounded-lg px-3 py-1.5 text-[10px] text-[var(--text-muted)] whitespace-nowrap shadow-xl">
                        Avg Quality (5 runs): <span className="font-medium text-[var(--text-primary)]">0.87</span>
                    </div>
                </div>
            )}

            <Handle type="source" position={Position.Right} className="!bg-transparent !border-0 !w-0 !h-0" />
        </div>
    );
}

/* ── Custom Node — Quality Gate ────────────────────────── */
interface QualityGateData {
    threshold: number;
    [key: string]: unknown;
}

function QualityGateNode({ data }: NodeProps<Node<QualityGateData>>) {
    const { threshold } = data;
    return (
        <div className="flex h-10 w-10 rotate-45 items-center justify-center rounded-sm border-2 border-[#F59E0B60] bg-gradient-to-br from-[var(--bg-elevated)] to-[var(--bg-surface)]">
            <Handle type="target" position={Position.Left} className="!bg-transparent !border-0 !w-0 !h-0" />
            <span className="mono-data -rotate-45 text-[9px] font-bold text-[#F59E0B]">
                {(threshold * 100).toFixed(0)}%
            </span>
            <Handle type="source" position={Position.Right} className="!bg-transparent !border-0 !w-0 !h-0" />
        </div>
    );
}

const nodeTypes = {
    agent: AgentNode,
    qualityGate: QualityGateNode,
};

/* ── Pipeline DAG Viewer ───────────────────────────────── */
interface PipelineDAGViewerProps {
    pipeline: Pipeline;
    className?: string;
}

export function PipelineDAGViewer({ pipeline, className }: PipelineDAGViewerProps) {
    const agents = pipeline.config_json?.agents ?? [];
    const threshold = pipeline.config_json?.quality_threshold ?? 0.6;

    const { nodes, edges } = useMemo(() => {
        const n: Node[] = [];
        const e: Edge[] = [];

        const spacing = 280;
        const gateSpacing = 150;
        let x = 0;

        agents.forEach((agent: string, i: number) => {
            const colors = AGENT_COLORS[agent] || AGENT_COLORS.orchestrator;
            const label = AGENT_DISPLAY_NAMES[agent]?.replace(" Agent", "") || agent;

            // Agent node
            n.push({
                id: agent,
                type: "agent",
                position: { x, y: 50 },
                data: {
                    label,
                    agentKey: agent,
                    color: colors.color,
                    icon: AGENT_ICONS[agent],
                },
            });

            // Quality gate between agents
            if (i < agents.length - 1) {
                const gateId = `gate-${i}`;
                const gateX = x + gateSpacing + 20;
                n.push({
                    id: gateId,
                    type: "qualityGate",
                    position: { x: gateX, y: 70 },
                    data: { threshold },
                });

                // Edge: agent → gate
                e.push({
                    id: `${agent}-${gateId}`,
                    source: agent,
                    target: gateId,
                    type: "default",
                    animated: true,
                    style: { stroke: colors.color, strokeWidth: 2 },
                    markerEnd: { type: MarkerType.ArrowClosed, color: colors.color, width: 12, height: 12 },
                    label: i === 0 ? "quality ≥ " + (threshold * 100).toFixed(0) + "%" : undefined,
                    labelStyle: { fill: "var(--text-dim)", fontSize: 9, fontFamily: "JetBrains Mono" },
                    labelBgStyle: { fill: "var(--bg-surface)", fillOpacity: 0.9 },
                    labelBgPadding: [4, 6] as [number, number],
                    labelBgBorderRadius: 4,
                });

                const nextAgent = agents[i + 1];
                const nextColor = AGENT_COLORS[nextAgent]?.color || "#3B82F6";
                // Edge: gate → next agent
                e.push({
                    id: `${gateId}-${nextAgent}`,
                    source: gateId,
                    target: nextAgent,
                    type: "default",
                    animated: true,
                    style: { stroke: nextColor, strokeWidth: 2, strokeDasharray: "6 3" },
                    markerEnd: { type: MarkerType.ArrowClosed, color: nextColor, width: 12, height: 12 },
                });
            }

            x += spacing;
        });

        return { nodes: n, edges: e };
    }, [agents, threshold]);

    if (agents.length === 0) {
        return (
            <div className={cn("nx-card p-5", className)}>
                <p className="text-sm text-[var(--text-dim)] text-center py-8">No agents configured</p>
            </div>
        );
    }

    return (
        <div className={cn("nx-card overflow-hidden", className)}>
            <div className="nx-card-header">
                <h4 className="section-header text-[var(--text-primary)]">
                    Pipeline Graph
                </h4>
            </div>
            <div style={{ height: 280 }}>
                <ReactFlow
                    nodes={nodes}
                    edges={edges}
                    nodeTypes={nodeTypes}
                    fitView
                    fitViewOptions={{ padding: 0.3 }}
                    proOptions={{ hideAttribution: true }}
                    nodesDraggable={false}
                    nodesConnectable={false}
                    elementsSelectable={false}
                    panOnDrag={false}
                    zoomOnScroll={false}
                    zoomOnPinch={false}
                    zoomOnDoubleClick={false}
                >
                    <Background
                        variant={BackgroundVariant.Dots}
                        color="#1E1E2A"
                        gap={16}
                        size={1}
                    />
                    <MiniMap
                        nodeColor={(node) => {
                            const data = node.data as AgentNodeData;
                            return data.color || "#3B82F6";
                        }}
                        maskColor="rgba(10,10,15,0.85)"
                        style={{
                            backgroundColor: "#111118",
                            borderRadius: 8,
                            border: "1px solid #2A2A3A",
                        }}
                        pannable={false}
                        zoomable={false}
                    />
                </ReactFlow>
            </div>
        </div>
    );
}
