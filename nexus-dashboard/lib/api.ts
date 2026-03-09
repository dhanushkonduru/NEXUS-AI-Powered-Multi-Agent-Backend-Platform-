import axios from "axios";
import type {
    Agent,
    AgentListResponse,
    AuthLoginRequest,
    AuthLoginResponse,
    AuthRegisterRequest,
    AuthRegisterResponse,
    CostMonthly,
    CostRunBreakdown,
    CostToday,
    Pipeline,
    PipelineRunDetail,
    PipelineRunListItem,
    PipelineTemplate,
    SystemHealth,
    TaskStats,
} from "./types";

const client = axios.create({
    baseURL: process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000",
    timeout: 30000,
    headers: { "Content-Type": "application/json" },
});

// ── Pipelines ────────────────────────────────────────────────

export async function getPipelines(page = 1, pageSize = 20): Promise<Pipeline[]> {
    const { data } = await client.get<Pipeline[]>("/api/pipelines/", {
        params: { page, page_size: pageSize },
    });
    return data;
}

export async function getPipeline(id: string): Promise<Pipeline> {
    const { data } = await client.get<Pipeline>(`/api/pipelines/${id}`);
    return data;
}

export async function createPipeline(payload: {
    name?: string;
    description?: string;
    template_id?: string;
    config?: Record<string, unknown>;
}): Promise<Pipeline> {
    const { data } = await client.post<Pipeline>("/api/pipelines/", payload);
    return data;
}

export async function getTemplates(): Promise<PipelineTemplate[]> {
    const { data } = await client.get<PipelineTemplate[]>("/api/pipelines/templates");
    return data;
}

export async function runPipeline(
    pipelineId: string,
    inputData: Record<string, unknown>
): Promise<{ id: string }> {
    const { data } = await client.post(`/api/pipelines/${pipelineId}/run`, {
        input_data: inputData,
    });
    return data;
}

// ── Runs ─────────────────────────────────────────────────────

export async function getRun(runId: string): Promise<PipelineRunDetail> {
    const { data } = await client.get<PipelineRunDetail>(`/api/runs/${runId}`);
    return data;
}

export async function getRuns(params?: {
    pipeline_id?: string;
    status?: string;
    page?: number;
    page_size?: number;
}): Promise<PipelineRunListItem[]> {
    const { data } = await client.get<PipelineRunListItem[]>("/api/runs/", { params });
    return data;
}

// ── Agents ───────────────────────────────────────────────────

export async function getAgents(): Promise<AgentListResponse> {
    const { data } = await client.get<AgentListResponse>("/api/agents/");
    return data;
}

export async function getAgent(name: string): Promise<Agent> {
    const { data } = await client.get<Agent>(`/api/agents/${name}`);
    return data;
}

// ── System ───────────────────────────────────────────────────

export async function getHealth(): Promise<SystemHealth> {
    const { data } = await client.get<SystemHealth>("/api/health");
    return data;
}

export async function getTaskStats(): Promise<TaskStats> {
    const { data } = await client.get<TaskStats>("/api/tasks/stats/summary");
    return data;
}

// ── Costs ────────────────────────────────────────────────────

export async function getCostsToday(): Promise<CostToday> {
    const { data } = await client.get<CostToday>("/api/costs/today");
    return data;
}

export async function getCostsMonthly(year?: number, month?: number): Promise<CostMonthly> {
    const { data } = await client.get<CostMonthly>("/api/costs/monthly", {
        params: { year, month },
    });
    return data;
}

export async function getCostsByRun(runId: string): Promise<CostRunBreakdown> {
    const { data } = await client.get<CostRunBreakdown>(`/api/costs/run/${runId}`);
    return data;
}

// ── Auth ─────────────────────────────────────────────────────

export async function authRegister(payload: AuthRegisterRequest): Promise<AuthRegisterResponse> {
    const { data } = await client.post<AuthRegisterResponse>("/api/auth/register", payload);
    return data;
}

export async function authLogin(payload: AuthLoginRequest): Promise<AuthLoginResponse> {
    const { data } = await client.post<AuthLoginResponse>("/api/auth/login", payload);
    return data;
}

export async function authRotateKey(): Promise<{ new_api_key: string; message: string }> {
    const { data } = await client.post<{ new_api_key: string; message: string }>("/api/auth/rotate-key");
    return data;
}

export default client;

