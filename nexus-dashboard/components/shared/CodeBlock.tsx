"use client";

import { cn } from "@/lib/utils";
import { useState } from "react";

interface CodeBlockProps {
    code: string;
    language?: string;
    title?: string;
    className?: string;
}

export function CodeBlock({ code, language = "json", title, className }: CodeBlockProps) {
    const [copied, setCopied] = useState(false);

    async function handleCopy() {
        await navigator.clipboard.writeText(code);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
    }

    return (
        <div className={cn("rounded-lg border border-[var(--border-color)] overflow-hidden", className)}>
            {title && (
                <div className="flex items-center justify-between border-b border-[var(--border-color)] bg-[var(--bg-elevated)] px-4 py-2">
                    <span className="text-xs font-medium text-[var(--text-muted)]">{title}</span>
                    <button
                        onClick={handleCopy}
                        className="text-xs text-[var(--text-muted)] hover:text-[var(--text-primary)] transition-colors"
                    >
                        {copied ? "✓ Copied" : "Copy"}
                    </button>
                </div>
            )}
            <div className="relative">
                {!title && (
                    <button
                        onClick={handleCopy}
                        className="absolute right-3 top-3 text-xs text-[var(--text-muted)] hover:text-[var(--text-primary)] transition-colors"
                    >
                        {copied ? "✓ Copied" : "Copy"}
                    </button>
                )}
                <pre className="overflow-x-auto bg-[var(--bg-surface)] p-4">
                    <code className="mono-data text-sm text-[var(--text-primary)] whitespace-pre-wrap break-words">
                        {code}
                    </code>
                </pre>
            </div>
        </div>
    );
}
