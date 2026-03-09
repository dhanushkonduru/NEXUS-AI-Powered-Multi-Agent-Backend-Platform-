"use client";

import { useState } from "react";

export default function SettingsPage() {
    return (
        <div className="space-y-8 max-w-4xl">
            <div>
                <h1 className="page-title">Settings</h1>
                <p className="description-text mt-2">Manage your API keys, cost limits, agent defaults, and connections.</p>
            </div>

            <APIKeysSection />
            <CostLimitsSection />
            <AgentDefaultsSection />
            <ConnectionsSection />
        </div>
    );
}

/* ── API Keys Section ──────────────────────────────────────────── */
function APIKeysSection() {
    const [showConfirm, setShowConfirm] = useState(false);
    const [copied, setCopied] = useState(false);
    const maskedKey = "nxs_****...****a7f3";

    const handleCopy = () => {
        navigator.clipboard.writeText(maskedKey);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
    };

    return (
        <div className="nx-card">
            <div className="nx-card-header">
                <div className="flex items-center gap-2">
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#3B82F6" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                        <path d="M21 2l-2 2m-7.61 7.61a5.5 5.5 0 1 1-7.78 7.78 5.5 5.5 0 0 1 7.78-7.78zm0 0L15.5 7.5m0 0l3 3L22 7l-3-3m-3.5 3.5L19 4" />
                    </svg>
                    <h2 className="text-sm font-bold text-[var(--text-primary)]">API Keys</h2>
                </div>
            </div>
            <div className="p-5 space-y-4">
                <div>
                    <span className="section-header">Current API Key</span>
                    <div className="flex items-center gap-3 mt-2">
                        <div className="flex-1 px-4 py-2.5 rounded-lg bg-[var(--bg-elevated)] border border-[var(--border-subtle)]">
                            <code className="mono-data text-sm text-[var(--text-muted)]">{maskedKey}</code>
                        </div>
                        <button
                            onClick={handleCopy}
                            className="px-3 py-2.5 rounded-lg bg-[var(--bg-elevated)] border border-[var(--border-color)] text-xs font-medium text-[var(--text-muted)] hover:text-[var(--text-primary)] hover:border-[#3B82F640] transition-all"
                            aria-label="Copy API key"
                        >
                            {copied ? "✓ Copied" : "Copy"}
                        </button>
                    </div>
                </div>
                <div className="flex items-center gap-3">
                    {!showConfirm ? (
                        <button
                            onClick={() => setShowConfirm(true)}
                            className="px-4 py-2 rounded-lg bg-[var(--bg-elevated)] border border-[#EF444440] text-xs font-medium text-[#EF4444] hover:bg-[#EF444410] transition-all"
                        >
                            Rotate Key
                        </button>
                    ) : (
                        <div className="flex items-center gap-2 animate-slide-in-up">
                            <span className="text-xs text-[#EF4444]">This will invalidate your current key. Continue?</span>
                            <button
                                onClick={() => setShowConfirm(false)}
                                className="px-3 py-1.5 rounded-lg bg-[#EF444420] border border-[#EF444440] text-xs font-medium text-[#EF4444] hover:bg-[#EF444430] transition-all"
                            >
                                Confirm Rotate
                            </button>
                            <button
                                onClick={() => setShowConfirm(false)}
                                className="px-3 py-1.5 rounded-lg text-xs text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                            >
                                Cancel
                            </button>
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}

/* ── Cost Limits Section ───────────────────────────────────────── */
function CostLimitsSection() {
    const [daily, setDaily] = useState(10);
    const [monthly, setMonthly] = useState(200);
    const [warning, setWarning] = useState(80);

    return (
        <div className="nx-card">
            <div className="nx-card-header">
                <div className="flex items-center gap-2">
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#10B981" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                        <line x1="12" y1="1" x2="12" y2="23" /><path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6" />
                    </svg>
                    <h2 className="text-sm font-bold text-[var(--text-primary)]">Cost Limits</h2>
                </div>
            </div>
            <div className="p-5 space-y-5">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                        <label className="section-header" htmlFor="daily-budget">Daily Budget (USD)</label>
                        <input
                            id="daily-budget"
                            type="number"
                            value={daily}
                            onChange={(e) => setDaily(Number(e.target.value))}
                            className="w-full mt-2 px-4 py-2.5 rounded-lg bg-[var(--bg-elevated)] border border-[var(--border-color)] mono-data text-sm text-[var(--text-primary)] focus:border-[#10B98160] focus:outline-none transition-colors"
                        />
                    </div>
                    <div>
                        <label className="section-header" htmlFor="monthly-budget">Monthly Budget (USD)</label>
                        <input
                            id="monthly-budget"
                            type="number"
                            value={monthly}
                            onChange={(e) => setMonthly(Number(e.target.value))}
                            className="w-full mt-2 px-4 py-2.5 rounded-lg bg-[var(--bg-elevated)] border border-[var(--border-color)] mono-data text-sm text-[var(--text-primary)] focus:border-[#10B98160] focus:outline-none transition-colors"
                        />
                    </div>
                </div>
                <div>
                    <label className="section-header" htmlFor="warning-threshold">Warning Threshold ({warning}%)</label>
                    <input
                        id="warning-threshold"
                        type="range"
                        min={50}
                        max={100}
                        value={warning}
                        onChange={(e) => setWarning(Number(e.target.value))}
                        className="w-full mt-2 accent-[#10B981]"
                    />
                    <div className="flex justify-between text-[10px] text-[var(--text-dim)] mt-1">
                        <span>50%</span>
                        <span>Alert when budget reaches {warning}%</span>
                        <span>100%</span>
                    </div>
                </div>
            </div>
        </div>
    );
}

/* ── Agent Defaults Section ────────────────────────────────────── */
function AgentDefaultsSection() {
    const [model, setModel] = useState("gpt-4o");
    const [quality, setQuality] = useState(70);
    const [retries, setRetries] = useState(3);

    return (
        <div className="nx-card">
            <div className="nx-card-header">
                <div className="flex items-center gap-2">
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#8B5CF6" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                        <rect x="8" y="8" width="8" height="8" rx="2" /><path d="M12 2v6M12 16v6M2 12h6M16 12h6" />
                    </svg>
                    <h2 className="text-sm font-bold text-[var(--text-primary)]">Agent Defaults</h2>
                </div>
            </div>
            <div className="p-5 space-y-5">
                <div>
                    <label className="section-header" htmlFor="default-model">Default Model</label>
                    <select
                        id="default-model"
                        value={model}
                        onChange={(e) => setModel(e.target.value)}
                        className="w-full mt-2 px-4 py-2.5 rounded-lg bg-[var(--bg-elevated)] border border-[var(--border-color)] text-sm text-[var(--text-primary)] focus:border-[#8B5CF660] focus:outline-none transition-colors appearance-none cursor-pointer"
                    >
                        <option value="gpt-4o">GPT-4o ($2.50/$10.00 per 1M)</option>
                        <option value="gpt-4o-mini">GPT-4o Mini ($0.15/$0.60 per 1M)</option>
                        <option value="claude-3-5-sonnet">Claude 3.5 Sonnet ($3.00/$15.00 per 1M)</option>
                        <option value="gpt-3.5-turbo">GPT-3.5 Turbo ($0.50/$1.50 per 1M)</option>
                    </select>
                </div>
                <div>
                    <label className="section-header" htmlFor="quality-threshold">Quality Threshold ({quality}%)</label>
                    <input
                        id="quality-threshold"
                        type="range"
                        min={0}
                        max={100}
                        value={quality}
                        onChange={(e) => setQuality(Number(e.target.value))}
                        className="w-full mt-2 accent-[#8B5CF6]"
                    />
                    <div className="flex justify-between text-[10px] text-[var(--text-dim)] mt-1">
                        <span>0%</span>
                        <span>Agents retry if score &lt; {quality}%</span>
                        <span>100%</span>
                    </div>
                </div>
                <div>
                    <label className="section-header" htmlFor="max-retries">Max Retries</label>
                    <div className="flex items-center gap-3 mt-2">
                        {[1, 2, 3, 5].map((n) => (
                            <button
                                key={n}
                                onClick={() => setRetries(n)}
                                className={`px-4 py-2 rounded-lg text-sm font-medium transition-all ${
                                    retries === n
                                        ? "bg-[#8B5CF620] border border-[#8B5CF640] text-[#8B5CF6]"
                                        : "bg-[var(--bg-elevated)] border border-[var(--border-color)] text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                                }`}
                                aria-label={`Set max retries to ${n}`}
                            >
                                {n}
                            </button>
                        ))}
                    </div>
                </div>
            </div>
        </div>
    );
}

/* ── Connections Section ───────────────────────────────────────── */
function ConnectionsSection() {
    const [notionKey, setNotionKey] = useState("");
    const [notionDb, setNotionDb] = useState("");
    const [webhookUrl, setWebhookUrl] = useState("");
    const [webhookSecret, setWebhookSecret] = useState("");
    const [testResult, setTestResult] = useState<string | null>(null);

    const handleTestWebhook = () => {
        setTestResult("sending");
        setTimeout(() => setTestResult("success"), 1500);
    };

    return (
        <div className="nx-card">
            <div className="nx-card-header">
                <div className="flex items-center gap-2">
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#F59E0B" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                        <path d="M15 7h3a5 5 0 0 1 5 5 5 5 0 0 1-5 5h-3m-6 0H6a5 5 0 0 1-5-5 5 5 0 0 1 5-5h3" /><line x1="8" y1="12" x2="16" y2="12" />
                    </svg>
                    <h2 className="text-sm font-bold text-[var(--text-primary)]">Connections</h2>
                </div>
            </div>
            <div className="p-5 space-y-6">
                {/* Notion */}
                <div className="space-y-3">
                    <div className="flex items-center gap-2">
                        <span className="text-base">📝</span>
                        <span className="text-sm font-semibold text-[var(--text-primary)]">Notion</span>
                        <span className="status-badge status-badge-pending text-[9px]">Not Connected</span>
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                        <div>
                            <label className="section-header" htmlFor="notion-key">API Key</label>
                            <input
                                id="notion-key"
                                type="password"
                                value={notionKey}
                                onChange={(e) => setNotionKey(e.target.value)}
                                placeholder="ntn_..."
                                className="w-full mt-1.5 px-3 py-2 rounded-lg bg-[var(--bg-elevated)] border border-[var(--border-color)] text-sm text-[var(--text-primary)] placeholder:text-[var(--text-dim)] focus:border-[#F59E0B40] focus:outline-none transition-colors"
                            />
                        </div>
                        <div>
                            <label className="section-header" htmlFor="notion-db">Database ID</label>
                            <input
                                id="notion-db"
                                type="text"
                                value={notionDb}
                                onChange={(e) => setNotionDb(e.target.value)}
                                placeholder="abc123..."
                                className="w-full mt-1.5 px-3 py-2 rounded-lg bg-[var(--bg-elevated)] border border-[var(--border-color)] text-sm text-[var(--text-primary)] placeholder:text-[var(--text-dim)] focus:border-[#F59E0B40] focus:outline-none transition-colors"
                            />
                        </div>
                    </div>
                </div>

                <div className="border-t border-[var(--border-subtle)]" />

                {/* Webhook */}
                <div className="space-y-3">
                    <div className="flex items-center gap-2">
                        <span className="text-base">🌐</span>
                        <span className="text-sm font-semibold text-[var(--text-primary)]">Webhook</span>
                    </div>
                    <div>
                        <label className="section-header" htmlFor="webhook-url">URL</label>
                        <input
                            id="webhook-url"
                            type="url"
                            value={webhookUrl}
                            onChange={(e) => setWebhookUrl(e.target.value)}
                            placeholder="https://your-endpoint.com/webhook"
                            className="w-full mt-1.5 px-3 py-2 rounded-lg bg-[var(--bg-elevated)] border border-[var(--border-color)] text-sm text-[var(--text-primary)] placeholder:text-[var(--text-dim)] focus:border-[#3B82F640] focus:outline-none transition-colors"
                        />
                    </div>
                    <div>
                        <label className="section-header" htmlFor="webhook-secret">Secret (for HMAC signature)</label>
                        <input
                            id="webhook-secret"
                            type="password"
                            value={webhookSecret}
                            onChange={(e) => setWebhookSecret(e.target.value)}
                            placeholder="your-webhook-secret"
                            className="w-full mt-1.5 px-3 py-2 rounded-lg bg-[var(--bg-elevated)] border border-[var(--border-color)] text-sm text-[var(--text-primary)] placeholder:text-[var(--text-dim)] focus:border-[#3B82F640] focus:outline-none transition-colors"
                        />
                    </div>
                    <button
                        onClick={handleTestWebhook}
                        disabled={!webhookUrl}
                        className="px-4 py-2 rounded-lg bg-[var(--bg-elevated)] border border-[var(--border-color)] text-xs font-medium text-[var(--text-muted)] hover:text-[var(--text-primary)] hover:border-[#3B82F640] disabled:opacity-40 disabled:cursor-not-allowed transition-all"
                        aria-label="Test webhook connection"
                    >
                        {testResult === "sending" && (
                            <span className="inline-flex items-center gap-2">
                                <span className="h-3 w-3 rounded-full border-2 border-[#3B82F6] border-t-transparent animate-spin" />
                                Sending...
                            </span>
                        )}
                        {testResult === "success" && (
                            <span className="text-[#10B981]">✓ Test Successful</span>
                        )}
                        {!testResult && "Send Test Payload"}
                    </button>
                </div>
            </div>
        </div>
    );
}
