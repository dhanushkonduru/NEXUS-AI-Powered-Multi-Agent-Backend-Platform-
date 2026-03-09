/* ── NEXUS TypeScript Interfaces ──────────────────────────────── */

export type AgentStatus = "pending" | "running" | "completed" | "failed" | "retrying" | "skipped";
export type RunStatus = "PENDING" | "RUNNING" | "PAUSED" | "COMPLETED" | "FAILED" | "CANCELLED";

export interface Agent {
    name: string;
    display_name: string;
    description: string;
    version: string;
    input_schema: Record<string, unknown>;
    output_schema: Record<string, unknown>;
    tools: string[];
    supported_models: string[];
    avg_duration_ms: number | null;
    avg_tokens: number | null;
    total_runs: number;
    success_rate: number | null;
}

export interface AgentListResponse {
    agents: Agent[];
    total: number;
}

export interface Pipeline {
    id: string;
    name: string;
    description: string | null;
    config_json: PipelineConfig;
    version: number;
    created_by: string;
    created_at: string;
    updated_at: string;
}

export interface PipelineConfig {
    name: string;
    description?: string;
    agents: string[];
    nodes: PipelineNode[];
    execution_mode: "sequential" | "parallel";
    quality_threshold: number;
    max_retries: number;
    timeout_seconds?: number;
    output_destination?: "api" | "notion" | "webhook";
    webhook_url?: string;
}

export interface PipelineNode {
    agent_name: string;
    depends_on: string[];
    params: Record<string, unknown>;
    max_retries?: number;
    timeout_seconds?: number;
}

export interface PipelineTemplate {
    template_id: string;
    name: string;
    description: string;
    agents: string[];
    execution_mode: string;
    quality_threshold: number;
}

export interface PipelineRunDetail {
    id: string;
    pipeline_id: string;
    status: RunStatus;
    input_data: Record<string, unknown>;
    final_output: {
        agent_outputs?: Record<string, unknown>;
        quality_scores?: Record<string, number>;
    } | null;
    started_at: string | null;
    completed_at: string | null;
    error_message: string | null;
    total_tokens_used: number;
    total_duration_ms: number;
    celery_task_id: string | null;
    agents: AgentRunDetail[];
    created_at: string;
    updated_at: string;
}

export interface AgentRunDetail {
    id: string;
    agent_name: string;
    status: string;
    duration_ms: number;
    tokens_used: number;
    quality_score: number | null;
    retry_count: number;
    output_preview: string;
    error_message: string | null;
    input_data: Record<string, unknown>;
    output_data: Record<string, unknown> | null;
    created_at: string;
}

export interface PipelineRunListItem {
    id: string;
    pipeline_id: string;
    status: RunStatus;
    started_at: string | null;
    completed_at: string | null;
    total_tokens_used: number;
    total_duration_ms: number;
    created_at: string;
}

export interface RunEvent {
    agent: string;
    event: string;
    data: Record<string, unknown>;
    timestamp: string;
}

export interface AgentState {
    status: AgentStatus;
    startedAt?: string;
    completedAt?: string;
    duration_ms?: number;
    tokens_used?: number;
    quality_score?: number;
    output?: Record<string, unknown>;
    error?: string;
    retryCount?: number;
    logs: LogEntry[];
}

export interface LogEntry {
    timestamp: string;
    message: string;
    level: "info" | "success" | "warning" | "error";
}

export type AgentStateMap = Record<string, AgentState>;

export interface SystemHealth {
    status: string;
    version: string;
    timestamp: string;
    services: {
        database: { status: string; latency_ms?: number; error?: string };
        redis: { status: string; latency_ms?: number; error?: string };
        celery: { status: string; workers: number; queued_tasks: number };
    };
    agents: Record<string, { status: string; version: string }>;
    costs: { today_usd: number };
}

export interface TaskStats {
    total_tasks: number;
    total_tokens: number;
    avg_duration_ms: number;
    total_duration_ms: number;
    status_breakdown: Record<string, number>;
    agent_breakdown: Record<string, {
        count: number;
        avg_duration_ms: number;
        avg_tokens: number;
    }>;
}

// ── Phase 4: Cost Tracking Interfaces ────────────────────────

export interface CostToday {
    total_usd: number;
    runs_count: number;
    by_agent: Record<string, {
        cost_usd: number;
        input_tokens: number;
        output_tokens: number;
    }>;
}

export interface CostMonthly {
    year: number;
    month: number;
    total_usd: number;
    by_day: { date: string; usd: number }[];
}

export interface CostRunBreakdown {
    run_id: string;
    total_usd: number;
    by_agent: Record<string, number>;
}

// ── Phase 4: Auth Interfaces ────────────────────────────────

export interface AuthRegisterRequest {
    email: string;
    password: string;
    display_name?: string;
}

export interface AuthRegisterResponse {
    user_id: string;
    email: string;
    api_key: string;
}

export interface AuthLoginRequest {
    email: string;
    password: string;
}

export interface AuthLoginResponse {
    access_token: string;
    token_type: string;
    expires_in: number;
    user_id: string;
    email: string;
}

// ── Phase 4: User Settings Interfaces ───────────────────────

export interface UserSettings {
    apiKey: {
        masked: string;
        lastRotated?: string;
    };
    costLimits: {
        dailyBudgetUsd: number;
        monthlyBudgetUsd: number;
        warningThresholdPct: number;
    };
    agentDefaults: {
        model: string;
        qualityThreshold: number;
        maxRetries: number;
    };
    connections: {
        notion: { connected: boolean; databaseId?: string };
        webhook: { url?: string; hasSecret: boolean };
    };
}

// Agent color mapping
export const AGENT_COLORS: Record<string, { color: string; dim: string; muted: string; glow: string }> = {
    research: { color: "#06B6D4", dim: "#06B6D420", muted: "#06B6D440", glow: "agent-glow-cyan" },
    writer: { color: "#8B5CF6", dim: "#8B5CF620", muted: "#8B5CF640", glow: "agent-glow-violet" },
    seo: { color: "#10B981", dim: "#10B98120", muted: "#10B98140", glow: "agent-glow-emerald" },
    publisher: { color: "#F59E0B", dim: "#F59E0B20", muted: "#F59E0B40", glow: "agent-glow-amber" },
    orchestrator: { color: "#3B82F6", dim: "#3B82F620", muted: "#3B82F640", glow: "agent-glow-blue" },
};

export const AGENT_DISPLAY_NAMES: Record<string, string> = {
    research: "Research Agent",
    writer: "Writer Agent",
    seo: "SEO Agent",
    publisher: "Publisher Agent",
    orchestrator: "Orchestrator",
};

export const STATUS_COLORS: Record<string, string> = {
    PENDING: "#64748B",
    RUNNING: "#3B82F6",
    PAUSED: "#F59E0B",
    COMPLETED: "#10B981",
    FAILED: "#EF4444",
    CANCELLED: "#64748B",
    pending: "#64748B",
    running: "#3B82F6",
    completed: "#10B981",
    failed: "#EF4444",
    retrying: "#F59E0B",
    skipped: "#64748B",
};

