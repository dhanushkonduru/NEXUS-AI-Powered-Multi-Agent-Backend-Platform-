"use client";

import { useState } from "react";
import ReactMarkdown from "react-markdown";
import { CodeBlock } from "@/components/shared/CodeBlock";
import { cn } from "@/lib/utils";

interface OutputViewerProps {
    output: Record<string, unknown> | null;
    className?: string;
}

const TABS = ["Article", "SEO Data", "Raw JSON"] as const;
type Tab = typeof TABS[number];

function getSeoField<T>(seoData: Record<string, unknown>, key: string, fallback: T): T {
    const val = seoData?.[key];
    return (val as T) ?? fallback;
}

/** Circular progress ring for SEO / readability scores */
function CircularScore({ score, label, color }: { score: number; label: string; color: string }) {
    const radius = 28;
    const circumference = 2 * Math.PI * radius;
    const pct = Math.min(score, 1);
    const offset = circumference * (1 - pct);

    return (
        <div className="flex flex-col items-center gap-2">
            <div className="relative h-16 w-16">
                <svg width="64" height="64" viewBox="0 0 64 64" className="-rotate-90">
                    {/* Track */}
                    <circle
                        cx="32" cy="32" r={radius}
                        fill="none"
                        stroke="var(--bg-elevated)"
                        strokeWidth="4"
                    />
                    {/* Progress */}
                    <circle
                        cx="32" cy="32" r={radius}
                        fill="none"
                        stroke={color}
                        strokeWidth="4"
                        strokeLinecap="round"
                        strokeDasharray={circumference}
                        strokeDashoffset={offset}
                        style={{ transition: "stroke-dashoffset 1s ease-out" }}
                    />
                </svg>
                <div className="absolute inset-0 flex items-center justify-center">
                    <span className="data-value text-sm font-bold" style={{ color }}>
                        {(score * 100).toFixed(0)}
                    </span>
                </div>
            </div>
            <span className="section-header">{label}</span>
        </div>
    );
}

export function OutputViewer({ output, className }: OutputViewerProps) {
    const [activeTab, setActiveTab] = useState<Tab>("Article");
    const [copied, setCopied] = useState(false);

    if (!output) return null;

    const agentOutputs = (output as Record<string, Record<string, unknown>>)?.agent_outputs || output;
    const seoData: Record<string, unknown> = (agentOutputs as Record<string, Record<string, unknown>>)?.seo || {};
    const writerData: Record<string, unknown> = (agentOutputs as Record<string, Record<string, unknown>>)?.writer || {};

    const articleContent: string =
        getSeoField<string>(seoData, "optimized_content", "") ||
        getSeoField<string>(writerData, "content", "");
    const articleTitle: string =
        getSeoField<string>(seoData, "optimized_title", "") ||
        getSeoField<string>(writerData, "title", "Untitled");

    const metaTitle = getSeoField<string>(seoData, "optimized_title", "—");
    const metaDescription = getSeoField<string>(seoData, "meta_description", "—");
    const targetKeywords: string[] = Array.isArray(seoData?.target_keywords) ? (seoData.target_keywords as string[]) : [];
    const seoScore = getSeoField<number | null>(seoData, "seo_score", null);
    const readabilityScore = getSeoField<number | null>(seoData, "readability_score", null);
    const jsonLdSchema = seoData?.json_ld_schema ?? null;

    // Word count and read time
    const wordCount = articleContent ? articleContent.split(/\s+/).length : 0;
    const readTime = Math.max(1, Math.ceil(wordCount / 200));

    function handleCopy() {
        let text = "";
        if (activeTab === "Article") text = articleContent || articleTitle;
        else if (activeTab === "SEO Data") text = JSON.stringify(seoData, null, 2);
        else text = JSON.stringify(output, null, 2);
        navigator.clipboard.writeText(text);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
    }

    return (
        <div className={cn("nx-card overflow-hidden", className)}>
            {/* Tabs */}
            <div className="flex items-center border-b border-[var(--border-color)]">
                <div className="flex flex-1">
                    {TABS.map((tab) => (
                        <button
                            key={tab}
                            onClick={() => setActiveTab(tab)}
                            className={cn(
                                "px-4 py-2.5 text-xs font-medium transition-colors",
                                activeTab === tab
                                    ? "border-b-2 border-[#3B82F6] text-[#3B82F6] bg-[#3B82F608]"
                                    : "text-[var(--text-muted)] hover:text-[var(--text-primary)] hover:bg-[var(--bg-elevated)]"
                            )}
                        >
                            {tab}
                        </button>
                    ))}
                </div>
                <button
                    onClick={handleCopy}
                    className={cn(
                        "mr-2 flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-[10px] font-medium transition-all",
                        copied
                            ? "bg-[#10B98115] text-[#10B981] border border-[#10B98130]"
                            : "text-[var(--text-muted)] hover:bg-[var(--bg-elevated)] hover:text-[var(--text-primary)]"
                    )}
                    title="Copy to clipboard"
                    aria-label="Copy content to clipboard"
                >
                    {copied ? (
                        <>
                            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                                <path d="M20 6L9 17l-5-5" />
                            </svg>
                            Copied!
                        </>
                    ) : (
                        <>
                            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                                <rect x="9" y="9" width="13" height="13" rx="2" /><path d="M5 15H4a2 2 0 01-2-2V4a2 2 0 012-2h9a2 2 0 012 2v1" />
                            </svg>
                            Copy
                        </>
                    )}
                </button>
            </div>

            {/* Content */}
            <div className="p-5 max-h-[500px] overflow-y-auto">
                {activeTab === "Article" && (
                    <div className="prose prose-invert prose-sm max-w-none">
                        {/* Article header with stats */}
                        <div className="flex items-center justify-between mb-4 pb-3 border-b border-[var(--border-subtle)]">
                            <h2 className="font-heading text-xl font-bold text-[var(--text-primary)] !mb-0 !mt-0">
                                {articleTitle}
                            </h2>
                            {wordCount > 0 && (
                                <div className="flex items-center gap-3 flex-shrink-0">
                                    <span className="mono-data text-[10px] text-[var(--text-dim)]">
                                        {wordCount.toLocaleString()} words
                                    </span>
                                    <span className="mono-data text-[10px] text-[var(--text-dim)]">
                                        ~{readTime} min read
                                    </span>
                                </div>
                            )}
                        </div>
                        {articleContent ? (
                            <div className="text-sm leading-relaxed text-[var(--text-muted)] [&_h2]:text-[var(--text-primary)] [&_h2]:font-heading [&_h2]:text-lg [&_h2]:font-semibold [&_h2]:mt-6 [&_h2]:mb-3 [&_h3]:text-[var(--text-primary)] [&_h3]:font-heading [&_h3]:text-base [&_h3]:font-semibold [&_h3]:mt-4 [&_h3]:mb-2 [&_p]:mb-3 [&_ul]:mb-3 [&_li]:mb-1 [&_strong]:text-[var(--text-primary)]">
                                <ReactMarkdown>{articleContent}</ReactMarkdown>
                            </div>
                        ) : (
                            <p className="text-sm italic text-[var(--text-dim)]">No article content available.</p>
                        )}
                    </div>
                )}

                {activeTab === "SEO Data" && (
                    <div className="space-y-5">
                        {/* Circular scores */}
                        {(seoScore != null || readabilityScore != null) && (
                            <div className="flex items-center gap-8 justify-center py-3 border-b border-[var(--border-subtle)]">
                                {seoScore != null && (
                                    <CircularScore
                                        score={seoScore}
                                        label="SEO Score"
                                        color={seoScore > 0.8 ? "#10B981" : seoScore > 0.5 ? "#F59E0B" : "#EF4444"}
                                    />
                                )}
                                {readabilityScore != null && (
                                    <CircularScore
                                        score={readabilityScore}
                                        label="Readability"
                                        color={readabilityScore > 0.7 ? "#06B6D4" : readabilityScore > 0.4 ? "#F59E0B" : "#EF4444"}
                                    />
                                )}
                            </div>
                        )}

                        {/* Meta Title */}
                        <div>
                            <label className="section-header">Meta Title</label>
                            <p className="mt-1 text-sm text-[var(--text-primary)]">{metaTitle}</p>
                            <span className="mono-data text-[10px] text-[var(--text-dim)]">{metaTitle.length} chars</span>
                        </div>

                        {/* Meta Description */}
                        <div>
                            <label className="section-header">Meta Description</label>
                            <p className="mt-1 text-sm text-[var(--text-muted)]">{metaDescription}</p>
                            <span className="mono-data text-[10px] text-[var(--text-dim)]">{metaDescription.length} chars</span>
                        </div>

                        {/* Keywords */}
                        <div>
                            <label className="section-header">Target Keywords</label>
                            <div className="mt-2 flex flex-wrap gap-1.5">
                                {targetKeywords.map((kw) => (
                                    <span
                                        key={kw}
                                        className="capability-badge"
                                        style={{ "--badge-color": "#10B981" } as React.CSSProperties}
                                    >
                                        {kw}
                                    </span>
                                ))}
                            </div>
                        </div>

                        {/* JSON-LD */}
                        {jsonLdSchema && (
                            <CodeBlock
                                code={JSON.stringify(jsonLdSchema, null, 2)}
                                title="JSON-LD Schema"
                            />
                        )}

                        {/* Publish to Notion button */}
                        <div className="border-t border-[var(--border-subtle)] pt-4">
                            <button
                                className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[var(--bg-elevated)] border border-[var(--border-color)] text-xs font-medium text-[var(--text-muted)] hover:text-[var(--text-primary)] hover:border-[#F59E0B40] transition-all"
                                aria-label="Publish to Notion"
                            >
                                <span className="text-base">📝</span>
                                Publish to Notion
                            </button>
                        </div>
                    </div>
                )}

                {activeTab === "Raw JSON" && (
                    <CodeBlock
                        code={JSON.stringify(output, null, 2)}
                        title="Pipeline Output"
                    />
                )}
            </div>
        </div>
    );
}
