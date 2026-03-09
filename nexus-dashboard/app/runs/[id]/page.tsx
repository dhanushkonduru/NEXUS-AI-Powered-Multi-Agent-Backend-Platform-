"use client";

import { use, useEffect, useState } from "react";
import { useRunWebSocket } from "@/hooks/useRunWebSocket";
import { AgentCard } from "@/components/runs/AgentCard";
import { PipelineProgress } from "@/components/runs/PipelineProgress";
import { LiveEventFeed } from "@/components/runs/LiveEventFeed";
import { OutputViewer } from "@/components/runs/OutputViewer";
import { RunTimeline } from "@/components/runs/RunTimeline";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { getRun } from "@/lib/api";
import { formatDuration, formatTokens, shortId } from "@/lib/utils";
import type { AgentState, AgentStateMap, PipelineRunDetail, RunStatus } from "@/lib/types";

function getDemoStates(): { states: AgentStateMap; status: RunStatus } {
  const now = Date.now();
  return {
    status: "RUNNING",
    states: {
      research: {
        status: "completed",
        startedAt: new Date(now - 45000).toISOString(),
        completedAt: new Date(now - 33000).toISOString(),
        duration_ms: 12400,
        tokens_used: 2341,
        quality_score: 0.84,
        logs: [
          { timestamp: new Date(now - 44000).toISOString(), message: "Searching sources...", level: "info" },
          { timestamp: new Date(now - 33000).toISOString(), message: "Research complete", level: "success" },
        ],
      },
      writer: {
        status: "running",
        startedAt: new Date(now - 32000).toISOString(),
        logs: [
          { timestamp: new Date(now - 30000).toISOString(), message: "Generating outline", level: "info" },
          { timestamp: new Date(now - 15000).toISOString(), message: "Writing section 2/4", level: "info" },
        ],
      },
      seo: {
        status: "pending",
        logs: [],
      },
    },
  };
}

export default function RunPage({ params }: { params: Promise<{ id: string }> }) {
  const { id: runId } = use(params);
  const [run, setRun] = useState<PipelineRunDetail | null>(null);
  const [elapsed, setElapsed] = useState(0);
  const [useDemo, setUseDemo] = useState(false);

  const { events, agentStates: wsStates, runStatus: wsStatus, isConnected } = useRunWebSocket(useDemo ? null : runId);

  useEffect(() => {
    async function fetchRun() {
      try {
        const data = await getRun(runId);
        setRun(data);
      } catch {
        setUseDemo(true);
      }
    }

    fetchRun();
    const interval = setInterval(fetchRun, 5000);
    return () => clearInterval(interval);
  }, [runId]);

  useEffect(() => {
    const timer = setInterval(() => setElapsed((v) => v + 1), 1000);
    return () => clearInterval(timer);
  }, []);

  const demoData = getDemoStates();
  const baseStates: AgentStateMap = useDemo ? demoData.states : wsStates;
  const runStatus: RunStatus = useDemo ? demoData.status : wsStatus || run?.status || "PENDING";

  const agentStates: AgentStateMap = { ...baseStates };

  const pipelineAgents = run?.agents?.length
    ? [...new Set(run.agents.map((a) => a.agent_name))]
    : Object.keys(agentStates).length > 0
      ? Object.keys(agentStates)
      : ["research", "writer", "seo"];

  if (run?.agents && Object.keys(wsStates).length === 0 && !useDemo) {
    for (const ar of run.agents) {
      if (!agentStates[ar.agent_name]) {
        agentStates[ar.agent_name] = {
          status:
            ar.status === "COMPLETED"
              ? "completed"
              : ar.status === "FAILED"
                ? "failed"
                : ar.status === "RUNNING"
                  ? "running"
                  : "pending",
          duration_ms: ar.duration_ms,
          tokens_used: ar.tokens_used,
          quality_score: ar.quality_score ?? undefined,
          error: ar.error_message ?? undefined,
          logs: [],
        } as AgentState;
      }
    }
  }

  const topic = (run?.input_data?.topic as string) || "The future of AI agents in software engineering";
  const totalTokens = run?.total_tokens_used || 0;
  const totalDuration = run?.total_duration_ms || elapsed * 1000;
  const isCompleted = runStatus === "COMPLETED";

  return (
    <div style={{ display: "grid", gap: "20px" }}>
      <header>
        <p className="section-label" style={{ marginBottom: "6px" }}>Pipeline Run</p>
        <div style={{ display: "flex", alignItems: "center", gap: "10px", flexWrap: "wrap" }}>
          <h1 className="page-title" style={{ fontSize: "24px" }}>{topic}</h1>
          <StatusBadge status={runStatus} size="sm" />
        </div>
        <div style={{ marginTop: "6px", display: "flex", gap: "10px", flexWrap: "wrap", color: "var(--text-muted)", fontSize: "11px" }}>
          <span className="mono">ID: {shortId(runId)}</span>
          <span className="mono">Duration: {formatDuration(totalDuration)}</span>
          <span className="mono">Tokens: {formatTokens(totalTokens)}</span>
          <span className="mono" style={{ color: isConnected ? "#34D399" : "#F87171" }}>
            {isConnected ? "LIVE" : "OFFLINE"}
          </span>
        </div>
      </header>

      <PipelineProgress agents={pipelineAgents} agentStates={agentStates} />

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,1fr)_360px]">
        <div style={{ display: "grid", gap: "12px" }}>
          {pipelineAgents.map((agent) => (
            <AgentCard
              key={agent}
              agentName={agent}
              state={agentStates[agent] || { status: "pending", logs: [] }}
            />
          ))}
        </div>

        <div style={{ display: "grid", gap: "12px" }}>
          <LiveEventFeed events={events} />
          {isCompleted && run?.final_output && <OutputViewer output={run.final_output} />}
        </div>
      </div>

      {Object.values(agentStates).some((s) => s.startedAt) && <RunTimeline agents={pipelineAgents} agentStates={agentStates} />}
    </div>
  );
}
