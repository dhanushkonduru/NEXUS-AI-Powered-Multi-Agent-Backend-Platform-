"use client";

import { useState } from "react";
import { cn } from "@/lib/utils";
import { AGENT_COLORS, AGENT_DISPLAY_NAMES } from "@/lib/types";
import { createPipeline } from "@/lib/api";

interface CreatePipelineModalProps {
    isOpen: boolean;
    onClose: () => void;
    onCreated: () => void;
}

const AVAILABLE_AGENTS = ["research", "writer", "seo", "publisher"];

export function CreatePipelineModal({ isOpen, onClose, onCreated }: CreatePipelineModalProps) {
    const [name, setName] = useState("Content Pipeline");
    const [description, setDescription] = useState("");
    const [selectedAgents, setSelectedAgents] = useState<string[]>(["research", "writer", "seo"]);
    const [threshold, setThreshold] = useState(0.6);
    const [maxRetries, setMaxRetries] = useState(2);
    const [destination, setDestination] = useState<"api" | "notion" | "webhook">("api");
    const [isSubmitting, setIsSubmitting] = useState(false);

    if (!isOpen) return null;

    function toggleAgent(agent: string) {
        setSelectedAgents((prev) =>
            prev.includes(agent)
                ? prev.filter((a) => a !== agent)
                : [...prev, agent]
        );
    }

    async function handleSubmit() {
        setIsSubmitting(true);
        try {
            await createPipeline({
                name,
                description,
                config: {
                    nodes: selectedAgents.map((agent, i) => ({
                        agent_name: agent,
                        depends_on: i > 0 ? [selectedAgents[i - 1]] : [],
                        params: {},
                    })),
                    execution_mode: "sequential",
                    quality_threshold: threshold,
                    max_retries: maxRetries,
                },
            });
            onCreated();
            onClose();
        } catch {
            // Error handling
        } finally {
            setIsSubmitting(false);
        }
    }

    return (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm">
            <div className="w-full max-w-lg rounded-2xl border border-[var(--border-color)] bg-[var(--bg-elevated)] p-6 animate-slide-in-up">
                <div className="flex items-center justify-between mb-6">
                    <h2 className="font-display text-lg font-bold text-[var(--text-primary)]">
                        Create Pipeline
                    </h2>
                    <button
                        onClick={onClose}
                        className="text-[var(--text-muted)] hover:text-[var(--text-primary)] transition-colors"
                    >
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                            <path d="M18 6L6 18M6 6l12 12" strokeLinecap="round" strokeLinejoin="round" />
                        </svg>
                    </button>
                </div>

                <div className="space-y-4">
                    {/* Name */}
                    <div>
                        <label className="text-xs font-medium text-[var(--text-muted)] mb-1.5 block">Pipeline Name</label>
                        <input
                            value={name}
                            onChange={(e) => setName(e.target.value)}
                            className="w-full rounded-lg border border-[var(--border-color)] bg-[var(--bg-surface)] px-3 py-2 text-sm text-[var(--text-primary)] focus:border-[#3B82F6] focus:outline-none transition-colors"
                            placeholder="My Pipeline"
                        />
                    </div>

                    {/* Description */}
                    <div>
                        <label className="text-xs font-medium text-[var(--text-muted)] mb-1.5 block">Description</label>
                        <textarea
                            value={description}
                            onChange={(e) => setDescription(e.target.value)}
                            className="w-full rounded-lg border border-[var(--border-color)] bg-[var(--bg-surface)] px-3 py-2 text-sm text-[var(--text-primary)] focus:border-[#3B82F6] focus:outline-none transition-colors resize-none"
                            rows={2}
                            placeholder="What this pipeline does..."
                        />
                    </div>

                    {/* Agent Selector */}
                    <div>
                        <label className="text-xs font-medium text-[var(--text-muted)] mb-2 block">
                            Agent Sequence (click to toggle)
                        </label>
                        <div className="flex flex-wrap gap-2">
                            {AVAILABLE_AGENTS.map((agent) => {
                                const colors = AGENT_COLORS[agent];
                                const selected = selectedAgents.includes(agent);
                                const label = AGENT_DISPLAY_NAMES[agent]?.replace(" Agent", "") || agent;
                                return (
                                    <button
                                        key={agent}
                                        onClick={() => toggleAgent(agent)}
                                        className={cn(
                                            "rounded-lg px-3 py-2 text-xs font-medium border transition-all",
                                            selected ? "border-current" : "border-[var(--border-color)] opacity-40"
                                        )}
                                        style={{
                                            color: colors?.color || "#3B82F6",
                                            background: selected ? `${colors?.color || "#3B82F6"}15` : "transparent",
                                            borderColor: selected ? colors?.color : undefined,
                                        }}
                                    >
                                        {selected && <span className="mr-1.5">✓</span>}
                                        {label}
                                    </button>
                                );
                            })}
                        </div>
                        {selectedAgents.length > 0 && (
                            <p className="mt-2 text-[10px] text-[var(--text-dim)]">
                                Flow: {selectedAgents.map((a) => AGENT_DISPLAY_NAMES[a]?.replace(" Agent", "")).join(" → ")}
                            </p>
                        )}
                    </div>

                    {/* Quality Threshold */}
                    <div>
                        <label className="text-xs font-medium text-[var(--text-muted)] mb-1.5 flex items-center justify-between">
                            <span>Quality Threshold</span>
                            <span
                                className="mono-data font-bold"
                                style={{
                                    color: threshold >= 0.7 ? "#10B981" : threshold >= 0.5 ? "#F59E0B" : "#EF4444",
                                }}
                            >
                                {(threshold * 100).toFixed(0)}%
                            </span>
                        </label>
                        <input
                            type="range"
                            min="0"
                            max="100"
                            value={threshold * 100}
                            onChange={(e) => setThreshold(Number(e.target.value) / 100)}
                            className="w-full accent-[#3B82F6]"
                        />
                    </div>

                    {/* Max Retries */}
                    <div>
                        <label className="text-xs font-medium text-[var(--text-muted)] mb-1.5 block">Max Retries</label>
                        <div className="flex gap-2">
                            {[0, 1, 2, 3].map((n) => (
                                <button
                                    key={n}
                                    onClick={() => setMaxRetries(n)}
                                    className={cn(
                                        "flex-1 rounded-lg border py-1.5 text-xs font-medium transition-colors",
                                        maxRetries === n
                                            ? "border-[#3B82F6] bg-[#3B82F615] text-[#3B82F6]"
                                            : "border-[var(--border-color)] text-[var(--text-muted)] hover:bg-[var(--bg-surface)]"
                                    )}
                                >
                                    {n}
                                </button>
                            ))}
                        </div>
                    </div>

                    {/* Submit */}
                    <button
                        onClick={handleSubmit}
                        disabled={isSubmitting || selectedAgents.length === 0 || !name.trim()}
                        className="mt-2 w-full rounded-lg bg-gradient-to-r from-[#3B82F6] to-[#8B5CF6] py-2.5 text-sm font-semibold text-white transition-all hover:opacity-90 disabled:opacity-40 disabled:cursor-not-allowed"
                    >
                        {isSubmitting ? "Creating..." : "Create Pipeline"}
                    </button>
                </div>
            </div>
        </div>
    );
}
